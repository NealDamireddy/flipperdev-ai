"""Submit only the authorized v2 inference job, with request/price/model guards."""
import hashlib
import json
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUCKET = 'flipperdev-qwen38-tuning-e1d3332f'
PREFIX = 'evaluation/four_pillars_20261030_scaffold_v2/attempt_01'
VERTEX = 'https://us-central1-aiplatform.googleapis.com/v1/projects/858144719257/locations/us-central1/customJobs'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


r = subprocess.run(['gcloud', 'auth', 'print-access-token'], capture_output=True, text=True, timeout=20)
if r.returncode:
    raise RuntimeError('Cloud authentication unavailable; no submission attempted')
HEADERS = {'Authorization': 'Bearer ' + r.stdout.strip()}


def api(url, data=None, method=None, content_type='application/json'):
    req = urllib.request.Request(url, data=data, headers={**HEADERS, 'Content-Type': content_type}, method=method)
    with urllib.request.urlopen(req, timeout=45) as response:
        raw = response.read()
    return raw


if (HERE / 'submission_attempted.json').exists():
    raise RuntimeError('Submission marker already exists. Inspect recorded job or list jobs; never retry blindly.')
job = json.loads((HERE / 'approved_inference_job.json').read_text())
spec = job['jobSpec']
assert spec['scheduling'] == {'timeout': '3600s', 'restartJobOnWorkerRestart': False, 'disableRetries': True}
worker = spec['workerPoolSpecs'][0]
assert len(spec['workerPoolSpecs']) == 1 and worker['replicaCount'] == '1'
assert worker['machineSpec'] == {'machineType': 'a2-ultragpu-1g', 'acceleratorType': 'NVIDIA_A100_80GB', 'acceleratorCount': 1}
assert worker['diskSpec'] == {'bootDiskType': 'pd-ssd', 'bootDiskSizeGb': 200}
assert worker['containerSpec']['imageUri'].endswith('@sha256:ea0192b6f98eb126b0c37ff23810856f64ddf2558f5c5efe94d7c31150e5b196')
requests = [json.loads(x) for x in (HERE / 'requests.jsonl').read_text().splitlines()]
args = worker['containerSpec']['args']
assert args[args.index('--requests-sha256') + 1] == digest(requests)
assert args[args.index('--requests-uri') + 1] == 'gs://' + BUCKET + '/' + PREFIX + '/requests.jsonl'
assert args[args.index('--output-uri') + 1] == 'gs://' + BUCKET + '/' + PREFIX + '/outputs'
assert len(requests) == 16 and len({x['request_id'] for x in requests}) == 16
for request in requests:
    assert request['request_sha256'] == digest({k:v for k,v in request.items() if k != 'request_sha256'})
    assert request['experiment_version'] == 'four_pillars_scaffolded_v2'

# Do not create a duplicate experiment, even if the Cloud Shell directory changed.
page = ''
while True:
    listing = json.loads(api(VERTEX + '?pageSize=100' + ('&pageToken=' + urllib.parse.quote(page) if page else '')))
    for existing in listing.get('customJobs', []):
        if existing.get('labels', {}).get('experiment') == 'four-pillars-scaffold-v2':
            raise RuntimeError('Existing v2 job found: ' + existing['name'] + ' ' + existing['state'])
        if 'baseline' in existing.get('displayName', ''):
            assert existing['state'] in {'JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'}, 'Another baseline is active'
    page = listing.get('nextPageToken')
    if not page:
        break

# Verify identical checkpoint objects before any new paid worker is allocated.
expected = json.loads((HERE / 'expected_runtime.json').read_text())
checkpoint_prefix = expected['checkpoint_uri'].split('/', 3)[3]
objects = []
page = ''
expected_names = {x['name'] for x in expected['checkpoint_objects']}
while True:
    url = 'https://storage.googleapis.com/storage/v1/b/' + BUCKET + '/o?prefix=' + urllib.parse.quote(checkpoint_prefix + '/', safe='')
    if page:
        url += '&pageToken=' + urllib.parse.quote(page, safe='')
    listing = json.loads(api(url))
    for blob in listing.get('items', []):
        if blob['name'] in expected_names:
            objects.append({'name':blob['name'], 'generation':str(blob['generation']), 'size':int(blob['size']), 'crc32c':blob['crc32c']})
    page = listing.get('nextPageToken')
    if not page:
        break
objects.sort(key=lambda x:x['name'])
assert digest(objects) == expected['checkpoint_manifest_sha256'], 'Checkpoint differs from v1'

# Refresh the same four official Cloud Billing Catalog SKUs used for v1.
skus = {'15A7-BDE1-23EB':12, 'E7EA-78F1-B4BA':170, '8FFC-6CDE-24D7':1, 'A005-98FE-36CC':200/730}
prices = {}
page = ''
while True:
    url = 'https://cloudbilling.googleapis.com/v1/services/C7E2-9256-1C43/skus?currencyCode=USD&pageSize=5000'
    if page:
        url += '&pageToken=' + urllib.parse.quote(page, safe='')
    listing = json.loads(api(url))
    for sku in listing.get('skus', []):
        if sku['skuId'] in skus:
            info = sorted(sku['pricingInfo'], key=lambda x:x['effectiveTime'])[-1]
            tiers = info['pricingExpression']['tieredRates']
            assert len(tiers) == 1, 'Unexpected pricing tiers'
            price = tiers[0]['unitPrice']
            prices[sku['skuId']] = {'description':sku['description'], 'unit':info['pricingExpression']['usageUnit'],
                'usd':int(price.get('units',0))+int(price.get('nanos',0))/1e9, 'effectiveTime':info['effectiveTime']}
    page = listing.get('nextPageToken')
    if not page:
        break
assert set(prices) == set(skus), 'Missing current SKU'
assert prices['A005-98FE-36CC']['unit'] == 'GiBy.mo'
assert prices['15A7-BDE1-23EB']['unit'] == 'h'
assert prices['8FFC-6CDE-24D7']['unit'] == 'h'
assert prices['E7EA-78F1-B4BA']['unit'] in {'h', 'GiBy.h'}
hourly = sum(prices[k]['usd'] * quantity for k, quantity in skus.items())
assert hourly <= 5.8354191, 'Price increased; reallocate within approved total before proceeding'
assert 4.692052928457615 + 4500/3600*hourly + 3.0 <= 15, 'Combined budget guard failed'
quote = {'official_skus': prices, 'combined_hourly_usd':hourly,
    'v1_conservative_compute_usd':4.692052928457615, 'v2_wall_clock_cancel_seconds':4500,
    'combined_compute_allocation_usd':4.692052928457615+4500/3600*hourly,
    'approved_total_usd':15, 'reserve_usd':15-4.692052928457615-4500/3600*hourly}
(HERE / 'fresh_price_check.json').write_text(json.dumps(quote, indent=2))
print('BUDGET_GUARD', json.dumps(quote), flush=True)

# Upload only frozen requests, with create-only semantics and a byte-exact reread.
raw = (HERE / 'requests.jsonl').read_bytes()
key = PREFIX + '/requests.jsonl'
api('https://storage.googleapis.com/upload/storage/v1/b/' + BUCKET + '/o?uploadType=media&ifGenerationMatch=0&name=' + urllib.parse.quote(key,safe=''),
    raw, 'POST', 'application/x-ndjson')
saved = api('https://storage.googleapis.com/storage/v1/b/' + BUCKET + '/o/' + urllib.parse.quote(key,safe='') + '?alt=media')
assert saved == raw, 'Uploaded request bytes changed'

# The marker is written before POST. An ambiguous HTTP response requires inspection,
# not resubmission. No automatic submission or inference retries are allowed.
(HERE / 'submission_attempted.json').write_text(json.dumps({'displayName':job['displayName'], 'requests_sha256':digest(requests)}))
created = json.loads(api(VERTEX, json.dumps(job).encode(), 'POST'))
(HERE / 'submission.json').write_text(json.dumps(created, indent=2))
subprocess.Popen([sys.executable, str(HERE / 'budget_watchdog.py')],
    stdout=(HERE / 'watchdog.log').open('a'), stderr=subprocess.STDOUT, start_new_session=True)
print('SUBMITTED_JOB', json.dumps({k:created.get(k) for k in ['name','state','createTime','displayName']}), flush=True)
