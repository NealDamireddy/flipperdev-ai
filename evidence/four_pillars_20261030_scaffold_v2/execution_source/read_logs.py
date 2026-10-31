"""Collect a bounded, recent log slice for the submitted job only."""
import json
import subprocess
import urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
receipt=json.loads((HERE/'submission.json').read_text())
auth=subprocess.run(['gcloud','auth','print-access-token'],capture_output=True,text=True,timeout=20)
if auth.returncode:
    raise RuntimeError('Cloud credentials need refresh')
job_id=receipt['name'].rsplit('/',1)[1]
query={'resourceNames':['projects/project-e1d3332f-7031-4e06-9a0'],
    'filter':f'resource.labels.job_id="{job_id}" AND timestamp>="{receipt["createTime"]}"',
    'orderBy':'timestamp desc','pageSize':6}
request=urllib.request.Request('https://logging.googleapis.com/v2/entries:list',data=json.dumps(query).encode(),
    headers={'Authorization':'Bearer '+auth.stdout.strip(),'Content-Type':'application/json'},method='POST')
data=json.load(urllib.request.urlopen(request,timeout=20))
(HERE/'logs_latest.json').write_text(json.dumps(data,indent=2))
print('V2_LOGS_BEGIN')
for entry in reversed(data.get('entries',[])):
    message=entry.get('textPayload',str(entry.get('jsonPayload',{})))
    print(json.dumps({'timestamp':entry.get('timestamp'),'message':message[:450]}))
print('V2_LOGS_END')
