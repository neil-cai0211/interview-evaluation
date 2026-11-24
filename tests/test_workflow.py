import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from apply_roles import apply
from transcribe_audio import normalize
from build_evaluation import build, length_summary, NS, W


class RoleDecisions(unittest.TestCase):
    def setUp(self):
        self.raw = {'segments': [
            {'id':1,'speaker_id':0,'start_ms':0,'end_ms':1000,'text':'请介绍你的经历。'},
            {'id':2,'speaker_id':1,'start_ms':1100,'end_ms':2000,'text':'我做过客服。'},
            {'id':3,'speaker_id':0,'start_ms':2100,'end_ms':3000,'text':'转正需要开单，是吗？'}]}
        self.decisions = {'speaker_roles':{'0':'面试官','1':'候选人'},'mapping_reason':'开场提问和自述支持映射。',
                          'overrides':[{'segment_id':3,'speaker_id':1,'reason':'整句属于候选人的追问，声音比对也支持同组。'}]}

    def test_evidenced_correction_preserves_raw_and_does_not_ask(self):
        before = copy.deepcopy(self.raw)
        result = apply(self.raw, self.decisions)
        self.assertEqual(result['segments'][2]['role'], '候选人')
        self.assertEqual(result['segments'][2]['raw_speaker_id'], 0)
        self.assertEqual(result['segments'][2]['speaker_id'], 1)
        self.assertFalse(result['needs_user_input'])
        self.assertEqual(self.raw, before)

    def test_only_material_unresolved_role_needs_user(self):
        decisions = copy.deepcopy(self.decisions)
        decisions['overrides'] = []
        decisions['unresolved'] = [{'segment_id':3,'reason':'短句有重叠，归属无法确定。','affects_evaluation':False}]
        self.assertFalse(apply(self.raw, decisions)['needs_user_input'])
        decisions['unresolved'][0]['affects_evaluation'] = True
        self.assertTrue(apply(self.raw, decisions)['needs_user_input'])

    def test_unknown_override_is_rejected(self):
        self.decisions['overrides'][0]['segment_id'] = 999
        with self.assertRaises(ValueError):
            apply(self.raw, self.decisions)

    def test_invalid_mapping_is_rejected(self):
        del self.decisions['speaker_roles']['1']
        with self.assertRaises(ValueError):
            apply(self.raw, self.decisions)

    def test_missing_speaker_is_not_silently_speaker_zero(self):
        with self.assertRaises(ValueError):
            normalize([{'sentence_info':[{'start':0,'end':100,'text':'测试'}]}])
        with self.assertRaises(ValueError):
            normalize([{'text':'有文字但没有分人结果'}])

    def test_invalid_timestamps_rejected(self):
        with self.assertRaises(ValueError):
            normalize([{'sentence_info':[{'spk':0,'start':100,'end':50,'text':'测试'}]}])


class EvaluationTemplate(unittest.TestCase):
    def test_all_conclusions_keep_yellow_red_bold_and_template_parts(self):
        from lxml import etree as E
        template = ROOT/'assets/template.docx'
        with ZipFile(template) as z:
            original = {n:z.read(n) for n in z.namelist()}
        with tempfile.TemporaryDirectory() as directory:
            for conclusion in ['通过','待定','不通过']:
                output = Path(directory)/(conclusion+'.docx')
                content = {'position':'示例岗位','name':'不确定姓名','name_confirmed':False,
                           'conclusion':conclusion,'professional':'根据面试事实分析能力。',
                           'histories':['有证据的任职经历。'],'strengths':['能说明工作流程。'],
                           'weaknesses':['案例细节需要进一步考察。'],'other':'来自自述的信息。'}
                build(content, template, output)
                with ZipFile(output) as z:
                    self.assertEqual([n for n in original if z.read(n)!=original[n]], ['word/document.xml'])
                    xml = E.fromstring(z.read('word/document.xml'))
                    run = xml.find('w:body/w:p',NS).findall('w:r',NS)[3]
                    self.assertEqual(''.join(run.xpath('.//w:t/text()',namespaces=NS)), conclusion)
                    self.assertEqual(run.find('w:rPr/w:highlight',NS).get(W('val')), 'yellow')
                    self.assertEqual(run.find('w:rPr/w:color',NS).get(W('val')), 'EE0000')
                    self.assertIsNotNone(run.find('w:rPr/w:b',NS))
                    self.assertNotIn('不确定姓名', ''.join(xml.xpath('//w:t/text()',namespaces=NS)))

    def test_long_histories_and_title_do_not_consume_body_target(self):
        content = {'professional':'具备接口测试经验。','strengths':['愿意协商配合。'],
                   'weaknesses':[],'other':'可接受异地。'}
        original = length_summary(content)
        content.update({'histories':['任职经历。'*500], 'position':'很长的岗位名称'*50,
                        'name':'很长的姓名'*50, 'conclusion':'待定'})
        self.assertEqual(length_summary(content), original)
        self.assertFalse(original['over_target'])

    def test_soft_target_does_not_reject_or_truncate_evaluation(self):
        from lxml import etree as E
        content = {'conclusion':'待定','professional':'必要分析。'*70+'关键事实末句'}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'long.docx'
            result = build(content, ROOT/'assets/template.docx', output)
            self.assertTrue(result['length_summary']['over_target'])
            self.assertTrue(result['length_summary']['advisory_only'])
            with ZipFile(output) as z:
                xml = E.fromstring(z.read('word/document.xml'))
                text = ''.join(xml.xpath('//w:t/text()',namespaces=NS))
                self.assertIn(content['professional'], text)

    def test_annotated_conclusion_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                build({'conclusion':'通过（建议复试）'}, ROOT/'assets/template.docx', Path(directory)/'invalid.docx')


if __name__ == '__main__':
    unittest.main()
