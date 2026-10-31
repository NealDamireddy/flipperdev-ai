"""Watch only v2, cancel at 75 minutes from creation, never submit another job."""
import json
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
receipt = json.loads((HERE / 'submission.json').read_text())
assert receipt['displayName'] == 'flipperdev-scaffolded-current-checkpoint-baseline-v2'
name = receipt['name']
assert name.startswith('projects/858144719257/locations/us-central1/customJobs/')
url = 'https://us-central1-aiplatform.googleapis.com/v1/' + name
created = datetime.fromisoformat(receipt['createTime'].replace('Z','+00:00'))
terminal = {'JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'}
while True:
    try:
        auth = subprocess.run(['gcloud','auth','print-access-token'], capture_output=True, text=True, timeout=20)
        if auth.returncode:
            raise RuntimeError('Credential refresh failed')
        headers = {'Authorization':'Bearer '+auth.stdout.strip()}
        request = urllib.request.Request(url, headers=headers)
        job = json.load(urllib.request.urlopen(request, timeout=20))
        (HERE / 'job_latest.json').write_text(json.dumps(job,indent=2))
        end = datetime.fromisoformat(job['endTime'].replace('Z','+00:00')) if job.get('endTime') else datetime.now(timezone.utc)
        elapsed = (end-created).total_seconds()
        status = {'name':name,'state':job['state'],'elapsed_wall_seconds':elapsed,
            'estimated_v2_compute_usd':elapsed/3600*5.835419,
            'estimated_combined_compute_usd':4.692052928457615+elapsed/3600*5.835419,
            'creation_wall_clock_cancel_seconds':4500,'job_runtime_timeout_seconds':3600}
        if job['state'] in terminal:
            status['terminal_verified'] = True
        elif elapsed >= 4500 and job['state'] != 'JOB_STATE_CANCELLING':
            cancel = urllib.request.Request(url+':cancel', data=b'{}',
                headers={**headers,'Content-Type':'application/json'}, method='POST')
            urllib.request.urlopen(cancel,timeout=20).read()
            status['budget_cancellation_requested'] = True
        (HERE / 'monitor_status.json').write_text(json.dumps(status,indent=2))
        print(json.dumps(status),flush=True)
        if status.get('terminal_verified'):
            break
    except Exception as error:
        print(json.dumps({'monitor_error':type(error).__name__,'message':str(error)[:160]}),flush=True)
    time.sleep(20)
