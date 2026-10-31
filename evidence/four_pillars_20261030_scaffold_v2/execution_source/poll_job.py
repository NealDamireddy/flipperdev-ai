"""Read this job and its incremental output; credentials are never printed."""
import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
auth = subprocess.run(['gcloud','auth','print-access-token'],capture_output=True,text=True,timeout=20)
if auth.returncode:
    raise RuntimeError('Cloud credentials need refresh')
headers = {'Authorization':'Bearer '+auth.stdout.strip()}
receipt = json.loads((HERE/'submission.json').read_text())
url = 'https://us-central1-aiplatform.googleapis.com/v1/'+receipt['name']
job = json.load(urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15))
(HERE/'job_latest.json').write_text(json.dumps(job,indent=2))
summary = {k:job.get(k) for k in ['name','state','createTime','startTime','endTime','error']}
for filename in ['responses.jsonl','runtime.json']:
    key = 'evaluation/four_pillars_20261030_scaffold_v2/attempt_01/outputs/'+filename
    url = 'https://storage.googleapis.com/storage/v1/b/flipperdev-qwen38-tuning-e1d3332f/o/'+urllib.parse.quote(key,safe='')+'?alt=media'
    try:
        data = urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15).read()
        (HERE/filename).write_bytes(data)
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
if (HERE/'responses.jsonl').exists():
    rows = [json.loads(x) for x in (HERE/'responses.jsonl').read_text().splitlines()]
    summary['received_generations'] = len(rows)
    summary['last_request_id'] = rows[-1]['request_id'] if rows else None
    summary['last_finish_reason'] = rows[-1]['finish_reason'] if rows else None
else:
    summary['received_generations'] = 0
summary['watchdog_last'] = (HERE/'watchdog.log').read_text().splitlines()[-1]
print('V2_POLL_BEGIN')
print(json.dumps(summary))
print('V2_POLL_END')
