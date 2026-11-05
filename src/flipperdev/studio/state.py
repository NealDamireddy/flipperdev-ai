import json
import os
from pathlib import Path
import re
import tempfile
import time
from flipperdev.config import PROJECT_ROOT

ROOT = PROJECT_ROOT
DEFAULT_STATE = ROOT / '.local/studio'

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(data, f, indent=2)
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)

def read(path, default=None):
    try: return json.loads(Path(path).read_text())
    except FileNotFoundError: return default

def identifier(value):
    if not re.fullmatch(r'[a-f0-9]{32}', value): raise ValueError('Invalid identifier')
    return value

def alive(pid):
    try: os.kill(int(pid), 0); return True
    except (OSError, TypeError, ValueError): return False

def event(directory, message):
    with (directory/'events.jsonl').open('a') as f:
        f.write(json.dumps({'time': time.time(), 'message': message})+'\n')
