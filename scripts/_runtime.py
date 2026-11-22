"""Host-specific runtime settings; never commit runtime.local.json."""
import json
import os
from pathlib import Path
import subprocess
import sys


def config():
    path = Path(__file__).resolve().parents[1] / 'runtime.local.json'
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}


def activate():
    settings = config()
    python = settings.get('python')
    if python and os.path.normcase(os.path.realpath(python)) != os.path.normcase(os.path.realpath(sys.executable)):
        if not Path(python).is_file():
            raise RuntimeError('Configured local Python is missing; recreate the audio environment.')
        raise SystemExit(subprocess.call([python, *sys.argv]))
    return settings
