"""Compare a disputed audio window against the existing anonymous speaker groups."""
import argparse
import json
from pathlib import Path
from _runtime import activate
from transcribe_audio import MODEL_IDS


def main():
    settings = activate()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio', required=True, help='The decoded audio-16k.wav from the transcription run')
    parser.add_argument('--raw', required=True)
    parser.add_argument('--start', type=float, required=True)
    parser.add_argument('--end', type=float, required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    import numpy as np
    import soundfile as sf
    import torch
    from funasr import AutoModel
    torch.set_num_threads(4)
    output = Path(args.output)
    if output.exists():
        raise ValueError('Use a new comparison output path.')
    audio, rate = sf.read(args.audio, dtype='float32')
    if rate != 16000 or audio.ndim != 1:
        raise ValueError('Use the run\'s 16kHz mono WAV.')
    if not 0 <= args.start < args.end <= len(audio)/rate:
        raise ValueError('Comparison window is outside the recording.')
    raw = json.loads(Path(args.raw).read_text(encoding='utf-8-sig'))
    segments = raw['segments']
    model_id = MODEL_IDS['spk']
    model = AutoModel(model=settings.get('model_dirs', {}).get(model_id, model_id),
                      device='cpu', ncpu=4, disable_update=True, disable_pbar=True)
    def vector(start, end):
        result = model.generate(input=audio[int(start*rate):int(end*rate)], fs=rate)
        v = result[0]['spk_embedding'].detach().cpu().numpy().reshape(-1)
        return v/(np.linalg.norm(v)+1e-12)
    target = vector(args.start, args.end)
    checks = []
    for speaker in sorted({s['speaker_id'] for s in segments}):
        candidates = [s for s in segments if s['speaker_id'] == speaker
                      and 2500 <= s['end_ms']-s['start_ms'] <= 15000
                      and (s['end_ms']/1000 < args.start or s['start_ms']/1000 > args.end)]
        if not candidates:
            continue
        picks = []
        for fraction in [0.1, 0.35, 0.65, 0.9]:
            pick = min(candidates, key=lambda s: abs(s['start_ms']/1000-len(audio)/rate*fraction))
            if pick not in picks:
                picks.append(pick)
        vectors = np.stack([vector(s['start_ms']/1000, s['end_ms']/1000) for s in picks])
        centroid = vectors.mean(axis=0)
        centroid /= np.linalg.norm(centroid)+1e-12
        checks.append({'speaker_id': speaker, 'cosine_similarity': round(float(target@centroid), 4),
                       'reference_segment_ids': [s['id'] for s in picks]})
    if not checks:
        raise ValueError('No usable reference segments remain outside the disputed window.')
    result = {'start_seconds': args.start, 'end_seconds': args.end, 'scores': checks,
              'closer_group': max(checks, key=lambda s:s['cosine_similarity'])['speaker_id'],
              'short_window': args.end-args.start < 1.5,
              'interpretation': 'Similarity is supporting evidence, not a probability or an independent accuracy benchmark. Combine with scenario and context.'}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
