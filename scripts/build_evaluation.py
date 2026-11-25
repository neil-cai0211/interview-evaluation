"""Fill the company's retained DOCX template and enforce the conclusion highlight."""
import argparse
import copy
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W = lambda tag: '{'+NS['w']+'}'+tag


def length_summary(content):
    """Conservative character estimate for the advisory, non-history body target."""
    total = 0
    for field in ['professional', 'strengths', 'weaknesses', 'other']:
        value = content.get(field) or ''
        text = '；'.join(value) if isinstance(value, list) else value
        total += sum(not char.isspace() for char in text)
    return {'characters_excluding_histories': total, 'target': 300,
            'over_target': total > 300, 'advisory_only': True,
            'counting': 'Non-whitespace content characters including punctuation; excludes title and histories. Not Word word count.'}


def build(content, template, output):
    from lxml import etree as E
    if content.get('conclusion') not in ['通过','待定','不通过']:
        raise ValueError('Conclusion must be 通过, 待定, or 不通过 without extra text.')
    template, output = Path(template).resolve(), Path(output).resolve()
    if output == template or output.exists():
        raise ValueError('Use a new output path; retain the original template.')
    with ZipFile(template) as zin:
        entries = zin.infolist()
        original = {entry.filename: zin.read(entry.filename) for entry in entries}
    xml = E.fromstring(original['word/document.xml'])
    body = xml.find('w:body', NS)
    paragraphs = body.findall('w:p', NS)
    if len(paragraphs) != 8 or len(paragraphs[0].findall('w:r', NS)) != 4:
        raise ValueError('Template structure changed; inspect it instead of guessing replacement positions.')
    def fill(element, text):
        nodes = element.findall('.//w:t', NS)
        if not nodes:
            raise ValueError('Expected a text slot in the template.')
        for node in nodes:
            node.text = ''
        nodes[0].text = text
        return element
    def label(text, prefix):
        return text if text.startswith(prefix) else prefix+text
    runs = paragraphs[0].findall('w:r', NS)
    sample_name = ''.join(runs[1].xpath('.//w:t/text()', namespaces=NS))
    name = content.get('name', '') if content.get('name_confirmed') is True else ''
    title = [content.get('position','')+'候选者', name, '的面试评估结论：', content['conclusion']]
    for run, text in zip(runs, title):
        fill(run, text)
    properties = runs[3].find('w:rPr', NS)
    highlight = properties.find('w:highlight', NS)
    if highlight is None:
        highlight = E.SubElement(properties, W('highlight'))
    highlight.set(W('val'), 'yellow')
    color = properties.find('w:color', NS)
    color.set(W('val'), 'EE0000')
    if properties.find('w:b', NS) is None:
        properties.insert(0, E.Element(W('b')))
    result = [paragraphs[0]]
    if content.get('professional'):
        result.append(fill(paragraphs[1], label(content['professional'], '专业层面：')))
    histories = content.get('histories', [])
    if histories:
        result.append(paragraphs[2])
        for index, text in enumerate(histories, 1):
            result.append(fill(copy.deepcopy(paragraphs[3]), f'{index}）{text}'))
    if content.get('strengths') or content.get('weaknesses'):
        result.append(paragraphs[4])
    for field, source, prefix in [('strengths',5,'1）优势：'),('weaknesses',6,'2）需要关注的点：')]:
        value = content.get(field, [])
        if value:
            text = '；'.join(value) if isinstance(value, list) else value
            result.append(fill(paragraphs[source], label(text, prefix)))
    if content.get('other'):
        result.append(fill(paragraphs[7], label(content['other'], '3、其他：')))
    if len(result) == 1:
        raise ValueError('An evaluation needs supported body content, not only a conclusion.')
    for paragraph in body.findall('w:p', NS):
        body.remove(paragraph)
    for index, paragraph in enumerate(result):
        body.insert(index, paragraph)
    updated = E.tostring(xml, encoding='UTF-8', xml_declaration=True, standalone=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'w', ZIP_DEFLATED) as zout:
        for entry in entries:
            zout.writestr(entry, updated if entry.filename == 'word/document.xml' else original[entry.filename])
    with ZipFile(output) as final:
        assert final.testzip() is None
        assert [n for n in original if original[n] != final.read(n)] == ['word/document.xml']
        final_xml = E.fromstring(final.read('word/document.xml'))
        conclusion = final_xml.find('w:body/w:p', NS).findall('w:r', NS)[3]
        assert conclusion.find('w:rPr/w:highlight', NS).get(W('val')) == 'yellow'
        text = ''.join(final_xml.xpath('//w:t/text()', namespaces=NS))
        if sample_name and sample_name != name and sample_name in text:
            raise ValueError('Template example name remains in the generated document.')
    return {'output': str(output), 'conclusion': content['conclusion'], 'highlight': 'yellow',
            'name_included': bool(name), 'visual_review_required': True, 'length_summary': length_summary(content)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--content', required=True)
    parser.add_argument('--template', default=str(Path(__file__).resolve().parents[1]/'assets/template.docx'))
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = build(json.loads(Path(args.content).read_text(encoding='utf-8-sig')), args.template, args.output)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
