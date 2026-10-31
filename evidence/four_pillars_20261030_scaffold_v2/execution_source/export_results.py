"""Export only whitelisted baseline artifacts through Cloud Shell stdout."""
import base64
import gzip
import hashlib
import json
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
if len(sys.argv)>1:
    index=int(sys.argv[1])
    assert index>=0
    encoded=(HERE/'results_export.b64').read_text()
    part=encoded[index*1000:(index+1)*1000]
    assert part
    print(f'V2_PART_{index}_BEGIN')
    print(chr(10).join(part[i:i+100] for i in range(0,len(part),100)))
    print(f'V2_PART_{index}_END')
    raise SystemExit(0)
requests={r['request_id']:r for r in [json.loads(x) for x in (HERE/'requests.jsonl').read_text().splitlines()]}
runtime=json.loads((HERE/'runtime.json').read_text())
expected=json.loads((HERE/'expected_runtime.json').read_text())
assert runtime['checkpoint_manifest_sha256']==expected['checkpoint_manifest_sha256']
responses=(HERE/'responses.jsonl').read_text()
rows=[json.loads(x) for x in responses.splitlines()]
assert len({r['request_id'] for r in rows})==len(rows)
for r in rows:
    assert r['request_id'] in requests
    assert r['request_sha256']==requests[r['request_id']]['request_sha256']
    assert r['model_resource']==expected['model_resource']
    assert r['checkpoint_manifest_sha256']==runtime['checkpoint_manifest_sha256']
job=json.loads((HERE/'job_latest.json').read_text())
bundle={'responses_jsonl':responses,'runtime':runtime,
    'execution_receipt':{k:job.get(k) for k in ['name','state','createTime','startTime','endTime','error']},
    'fresh_price_check':json.loads((HERE/'fresh_price_check.json').read_text()),
    'monitor_status':json.loads((HERE/'monitor_status.json').read_text())}
data=json.dumps(bundle,separators=(',',':')).encode()
encoded=base64.b64encode(gzip.compress(data)).decode()
(HERE/'results_export.b64').write_text(encoded)
print('V2_EXPORT_META_BEGIN')
print(json.dumps({'responses':len(rows),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),
    'encoded_chars':len(encoded),'parts':(len(encoded)+999)//1000}))
print('V2_EXPORT_META_END')
