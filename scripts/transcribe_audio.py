"""Local Chinese interview transcription with anonymous speaker labels."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

from _runtime import activate

MODEL_IDS = {
    'asr': 'iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch',
    'vad': 'iic/speech_fsmn_vad_zh-cn-16k-common-pytorch',
    'punc': 'iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch',
    'spk': 'iic/speech_campplus_sv_zh-cn_16k-common',
}


def prepare_audio(source, target):
    import av
    import wave
    samples = 0
    with av.open(str(source)) as container, wave.open(str(target), 'wb') as out:
        if not container.streams.audio:
            raise ValueError('Input contains no audio stream.')
        stream = container.streams.audio[0]
        expected = float(stream.duration * stream.time_base) if stream.duration is not None else None
        resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        for frame in container.decode(stream):
            for result in resampler.resample(frame):
                data = result.to_ndarray().astype('<i2').tobytes()
                out.writeframes(data)
                samples += len(data) // 2
        for result in resampler.resample(None):
            data = result.to_ndarray().astype('<i2').tobytes()
            out.writeframes(data)
            samples += len(data) // 2
    duration = samples / 16000
    if duration <= 0 or (expected is not None and abs(duration - expected) > 1):
        raise ValueError(f'Audio duration mismatch: source={expected}, decoded={duration}')
    return duration


def normalize(results):
    segments = []
    for entry in results:
        if entry.get('text') and not entry.get('sentence_info'):
            raise ValueError('ASR returned text without sentence-level speaker information.')
        for sentence in entry.get('sentence_info', []):
            if 'spk' not in sentence or 'start' not in sentence or 'end' not in sentence:
                raise ValueError('Missing speaker label or timestamps; do not silently assign speaker 0.')
            text = sentence.get('text', sentence.get('sentence', ''))
            if not text.strip():
                continue
            start, end = int(sentence['start']), int(sentence['end'])
            if start < 0 or end < start:
                raise ValueError('Invalid sentence timestamps.')
            segments.append({'id': len(segments) + 1, 'speaker_id': int(sentence['spk']),
                             'start_ms': start, 'end_ms': end, 'text': text})
    if not segments:
        raise ValueError('No speaker-labeled speech was returned.')
    return segments


def stamp(ms):
    seconds = int(ms / 1000)
    return f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}'


def run(args, settings):
    import torch
    from funasr import AutoModel
    import importlib.metadata
    source = Path(args.audio).resolve()
    output = Path(args.output).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Output directory is not empty; use a new directory to preserve prior runs.')
    output.mkdir(parents=True, exist_ok=True)
    cache = args.model_cache or settings.get('model_cache') or str(Path.home()/'.cache/interview-evaluation/models')
    os.environ['MODELSCOPE_CACHE'] = cache
    device = ('cuda:0' if torch.cuda.is_available() else 'cpu') if args.device == 'auto' else args.device
    torch.set_num_threads(args.threads)
    audio = output/'audio-16k.wav'
    duration = prepare_audio(source, audio)
    paths = settings.get('model_dirs', {})
    def model_path(key):
        model_id = MODEL_IDS[key]
        local = paths.get(model_id)
        if local and not Path(local).is_dir():
            raise FileNotFoundError(f'Configured model directory is missing: {local}')
        return local or model_id
    started = time.monotonic()
    model = AutoModel(model=model_path('asr'), vad_model=model_path('vad'),
                      vad_kwargs={'max_single_segment_time': 60000}, punc_model=model_path('punc'),
                      spk_model=model_path('spk'), device=device, ncpu=args.threads,
                      disable_update=True, disable_pbar=True)
    generation = {'input': str(audio), 'batch_size_s': args.batch_seconds}
    if args.speakers:
        generation['preset_spk_num'] = args.speakers
    result = model.generate(**generation)
    segments = normalize(result)
    if segments[-1]['end_ms'] > duration*1000 + 1000:
        raise ValueError('Transcript timestamps extend beyond the recording.')
    manifest = {'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'duration_seconds': duration, 'last_speech_end_ms': segments[-1]['end_ms'],
                'requested_speakers': args.speakers, 'output_speakers': sorted({s['speaker_id'] for s in segments}),
                'device': device, 'models': MODEL_IDS, 'local_only': True, 'role_assignment': 'not_yet_applied',
                'elapsed_seconds': round(time.monotonic()-started, 2),
                'versions': {n: importlib.metadata.version(n) for n in ['torch','torchaudio','funasr','modelscope','av']}}
    (output/'segments.raw.json').write_text(json.dumps({'meta': manifest, 'segments': segments}, ensure_ascii=False, indent=2), encoding='utf8')
    lines = ['# Interview transcript — raw speaker labels', '', 'Anonymous labels are not verified names or roles.', '']
    lines.extend(f'[{stamp(s["start_ms"])}–{stamp(s["end_ms"])}] S{s["speaker_id"]}: {s["text"]}' for s in segments)
    (output/'transcript.raw.md').write_text('\n\n'.join(lines)+'\n', encoding='utf8')
    print(json.dumps({'output': str(output), 'segments': len(segments), 'speakers': manifest['output_speakers'],
                      'seconds': manifest['elapsed_seconds']}, ensure_ascii=False), flush=True)


def main():
    settings = activate()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audio')
    parser.add_argument('--output', required=True)
    parser.add_argument('--speakers', type=int, default=None, help='For a known two-person interview use 2; otherwise infer from the scenario.')
    parser.add_argument('--device', default='auto')
    parser.add_argument('--model-cache')
    parser.add_argument('--threads', type=int, default=8)
    parser.add_argument('--batch-seconds', type=int, default=60)
    args = parser.parse_args()
    if args.speakers is not None and args.speakers < 1:
        parser.error('--speakers must be positive')
    if args.threads < 1 or args.batch_seconds < 1:
        parser.error('threads and batch duration must be positive')
    run(args, settings)


if __name__ == '__main__':
    main()
