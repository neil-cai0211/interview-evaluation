"""Apply the agent's evidenced role judgments without overwriting raw labels."""
import argparse
import json
from pathlib import Path


def apply(raw, decisions):
    source = raw['segments']
    ids = [s['id'] for s in source]
    if len(ids) != len(set(ids)):
        raise ValueError('Raw segment ids must be unique.')
    speakers = {str(s['speaker_id']) for s in source}
    mapping = decisions.get('speaker_roles', {})
    if set(mapping) != speakers or any(not isinstance(v, str) or not v.strip() for v in mapping.values()):
        raise ValueError('Provide a nonempty scenario role for every speaker id, without extra ids.')
    if not decisions.get('mapping_reason', '').strip():
        raise ValueError('Explain the global role mapping.')
    overrides = decisions.get('overrides', [])
    override_map = {}
    for item in overrides:
        ident = item['segment_id']
        if ident not in ids or ident in override_map:
            raise ValueError('Override references a missing or duplicate segment id.')
        if str(item['speaker_id']) not in speakers or not item.get('reason', '').strip():
            raise ValueError('Override needs an existing speaker id and an evidence-based reason.')
        override_map[ident] = item
    unresolved = decisions.get('unresolved', [])
    unresolved_ids = set()
    for item in unresolved:
        if not isinstance(item.get('affects_evaluation', False), bool):
            raise ValueError('affects_evaluation must be a JSON boolean.')
        if item.get('segment_id') in unresolved_ids or item.get('segment_id') in override_map:
            raise ValueError('A segment cannot be both corrected and unresolved, or unresolved twice.')
        unresolved_ids.add(item.get('segment_id'))
        if item.get('segment_id') not in ids or not item.get('reason', '').strip():
            raise ValueError('Unresolved items need a valid segment id and reason.')
    result = []
    for segment in source:
        item = dict(segment)
        item['raw_speaker_id'] = segment['speaker_id']
        correction = override_map.get(segment['id'])
        item['speaker_id'] = int(correction['speaker_id']) if correction else segment['speaker_id']
        item['role'] = mapping[str(item['speaker_id'])]
        if correction:
            item['correction_reason'] = correction['reason']
        result.append(item)
    return {'meta': {**raw.get('meta', {}), 'role_assignment': 'agent_judgment'},
            'mapping_reason': decisions['mapping_reason'], 'segments': result,
            'unresolved': unresolved, 'needs_user_input': any(x.get('affects_evaluation', False) for x in unresolved)}


def stamp(ms):
    seconds = int(ms / 1000)
    return f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', required=True)
    parser.add_argument('--decisions', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    raw_path = Path(args.raw).resolve()
    decisions_path = Path(args.decisions).resolve()
    output = Path(args.output).resolve()
    targets = [output/'segments.roles.json', output/'transcript.roles.md']
    if raw_path in targets or decisions_path in targets or any(p.exists() for p in targets):
        raise ValueError('Use new output files; never overwrite raw evidence or prior results.')
    raw = json.loads(raw_path.read_text(encoding='utf-8-sig'))
    decisions = json.loads(decisions_path.read_text(encoding='utf-8-sig'))
    resolved = apply(raw, decisions)
    output.mkdir(parents=True, exist_ok=True)
    targets[0].write_text(json.dumps(resolved, ensure_ascii=False, indent=2), encoding='utf8')
    lines = ['# 面试对话', '', '角色由AI结合场景、声音分组和上下文判断；原始分组另行保留。', '']
    pending = {x['segment_id'] for x in resolved['unresolved']}
    for s in resolved['segments']:
        flag = '【归属待核】' if s['id'] in pending else ''
        lines.append(f'[{stamp(s["start_ms"])}–{stamp(s["end_ms"])}] **{s["role"]}**：{flag}{s["text"]}')
    targets[1].write_text('\n\n'.join(lines)+'\n', encoding='utf8')
    print(json.dumps({'segments': len(resolved['segments']), 'corrections': len(decisions.get('overrides', [])),
                      'needs_user_input': resolved['needs_user_input']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
