"""Terminate only our fault worker after its real-device barrier is durable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument('--python', required=True)
parser.add_argument('--worker', type=Path, required=True)
parser.add_argument('--mode', required=True)
parser.add_argument('--job', required=True)
parser.add_argument('--evidence', type=Path, required=True)
parser.add_argument('--port', required=True)
args = parser.parse_args()
args.evidence.mkdir(parents=True, exist_ok=False)
env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')
       and k not in ('PYTHONPATH', 'PYTHONHOME') and 'API_KEY' not in k}
command = [args.python, str(args.worker.resolve()), args.mode, args.job,
           str(args.evidence.resolve()), '--port', args.port]
with (args.evidence / 'stdout.txt').open('wb') as out, (args.evidence / 'stderr.txt').open('wb') as err:
    child = subprocess.Popen(command, stdout=out, stderr=err, env=env, start_new_session=True)
    deadline = time.monotonic() + 90
    marker = args.evidence / 'marker.json'
    while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
        time.sleep(.05)
    reached = marker.exists()
    if reached:
        record = json.loads(marker.read_text())
        if record['pid'] != child.pid:
            child.kill()
            child.wait()
            raise RuntimeError('marker does not belong to worker')
        child.send_signal(signal.SIGKILL)
    elif child.poll() is None:
        child.kill()
    code = child.wait(timeout=10)
receipt = {'command': command, 'pid': child.pid, 'barrier_reached': reached,
           'returncode': code, 'signal': 'SIGKILL' if code == -9 else None,
           'worker_sha256': hashlib.sha256(args.worker.read_bytes()).hexdigest(),
           'time_ns': time.time_ns()}
(args.evidence / 'kill.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if reached and code == -9 else 1)
