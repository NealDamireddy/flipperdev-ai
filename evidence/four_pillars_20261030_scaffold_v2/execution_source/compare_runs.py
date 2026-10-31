"""Compare frozen v1 with scaffolded v2; never rewrite the original evidence."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

RUN = Path(__file__).resolve().parents[1]
load = lambda p: json.loads(p.read_text())
baseline = load(RUN / 'baseline.json')
original = RUN.parent/Path(baseline['parent_run']).name
local_setup_images = {'account_gpu_quota_blocker.jpg','billing_activation_confirmation.jpg',
    'gpu_quota_approved.jpg','gpu_quota_request_submitted.jpg','cloud_shell_authorization.jpg'}
optional_missing = []
for name, expected in baseline['parent_files_sha256'].items():
    artifact = original/name
    if not artifact.exists():
        # Binary/editor caches and account setup screenshots are not distributed.
        assert (artifact.suffix in {'.fap','.elf'} or '/.vscode/' in '/'+name
                or name in local_setup_images), 'Required evidence missing: '+name
        optional_missing.append(name)
        continue
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == expected, name
old = load(original/'model_scorecard.json')
new = load(RUN/'staged_scorecard.json')
assert old['complete'] and new['complete'] and old['received_generations'] == new['received_generations'] == 16
old_raw = [json.loads(x) for x in (original/'attempt_01/responses.jsonl').read_text().splitlines()]
new_raw = [json.loads(x) for x in (RUN/'attempt_01/responses.jsonl').read_text().splitlines()]
runtime = load(RUN/'attempt_01/runtime.json')
old_runtime = load(original/'attempt_01/runtime.json')
assert runtime['checkpoint_manifest_sha256'] == baseline['checkpoint_manifest_sha256']
for key in ['model_resource','runtime','dtype','quantization','enable_thinking','training_performed']:
    assert runtime[key] == old_runtime[key], key
assert runtime['training_performed'] is False
assert load(RUN/'attempt_01/approved_inference_job.json')['jobSpec']['workerPoolSpecs'][0]['containerSpec']['imageUri'] == load(original/'approved_inference_job.json')['jobSpec']['workerPoolSpecs'][0]['containerSpec']['imageUri']
assert all(x['checkpoint_manifest_sha256'] == baseline['checkpoint_manifest_sha256'] for x in old_raw+new_raw)
old_rows = {r['request_id']:r for r in old['results']}
new_rows = {r['request_id']:r for r in new['results']}
assert old_rows.keys() == new_rows.keys()
paired = []
for rid in old_rows:
    a, b = old_rows[rid], new_rows[rid]
    paired.append({'request_id':rid,'v1_full_app_build_static_pass':a['build_and_static_checks_passed'],
        'v1_error':a.get('evaluation_error'), 'v2_scaffolded_build_static_pass':b['build_and_static_checks_passed'],
        'v2_diagnostic_build_success':b['diagnostic_build_success'],
        'v2_stage_status':{k:v['status'] for k,v in b['stages'].items()},
        'v2_errors':[{'stage':k,'details':v} for k,v in b['stages'].items() if v['status']=='fail']})
parse_time = lambda s:datetime.fromisoformat(s.replace('Z','+00:00'))
receipt = load(RUN/'attempt_01/execution_receipt.json')
seconds = (parse_time(receipt['endTime'])-parse_time(receipt['createTime'])).total_seconds()
quote = load(RUN/'attempt_01/fresh_price_check.json')
v2_cost = seconds/3600*quote['combined_hourly_usd']
cost = {'approved_total_usd':15,'v1_conservative_compute_usd':quote['v1_conservative_compute_usd'],
    'v2_conservative_compute_usd':v2_cost,'combined_conservative_compute_usd':quote['v1_conservative_compute_usd']+v2_cost,
    'submission_to_end_seconds':seconds,'actual_billing_verified':False,
    'basis':'Official machine/GPU/SSD SKUs multiplied by submission-to-terminal time, including provisioning. Ancillary billing and applicable taxes not reconciled.'}
assert receipt['state'] in {'JOB_STATE_SUCCEEDED','JOB_STATE_CANCELLED','JOB_STATE_FAILED','JOB_STATE_EXPIRED'}
assert cost['combined_conservative_compute_usd'] < 15
usage = {}
for version, raw in [('v1',old_raw),('v2',new_raw)]:
    usage[version] = {}
    for arm in ['no_rag','with_rag']:
        rows = [r for r in raw if r['request_id'].endswith(':'+arm)]
        usage[version][arm] = {'prompt_tokens':sum(r['usage']['prompt_tokens'] for r in rows),
            'completion_tokens':sum(r['usage']['completion_tokens'] for r in rows),
            'generation_seconds':sum(r['elapsed_seconds'] for r in rows),
            'output_limit_finishes':sum(r['finish_reason'] in {'length','max_tokens'} for r in rows),
            'duplicate_include_lines':sum(len(inc)-len(set(inc)) for r in rows
                for inc in [re.findall(r'(?m)^\s*#\s*include\s+([<\"].*[>\"])',r['assistant_text'])])}
report = {'design':'Eight exposed diagnostic tasks, paired single-shot generations in each version; same checkpoint, firmware, retrieval evidence, temperature, max output tokens and container image.',
    'comparison_scope':'v1 measures full-app generation; v2 supplies the manifest and entry-point contract and requests C only. Version-to-version pass changes measure the scaffold/output-contract intervention, not improved model weights or retrieval. Within-v2 arms differ only in appended RAG evidence.',
    'original_baseline_byte_identical':True if not optional_missing else None,
    'original_baseline_integrity':{'available_files_byte_identical':True,
        'recorded_files':len(baseline['parent_files_sha256']),
        'verified_available_files':len(baseline['parent_files_sha256'])-len(optional_missing),
        'optional_local_artifacts_unavailable':optional_missing},
    'checkpoint_manifest_sha256':baseline['checkpoint_manifest_sha256'],
    'v1':{arm:old[arm] for arm in ['no_rag','with_rag']},
    'v2':{arm:new[arm] for arm in ['no_rag','with_rag']},
    'paired_cases':paired,'usage':usage,'cost':cost,'execution':receipt,
    'limitations':['Build/static results are not functional correctness; no device or host behavior was executed.',
        'Harness manifest validity is a control check, not a model manifest-generation score.',
        'API-name checks are prefix-filtered and do not independently establish signature or constant correctness.',
        'Only eight tasks and one generation per arm. No population estimate or statistically reliable general RAG-effect estimate.',
        'v1 compilation was often blocked by invalid manifests, limiting direct comparison of C compilation.']}
rag_pairs={'both_pass':[],'rag_only_pass':[],'no_rag_only_pass':[],'both_fail':[]}
for task in sorted({r['task_id'] for r in new['results']}):
    plain=new_rows[task+':no_rag']['build_and_static_checks_passed']
    rag=new_rows[task+':with_rag']['build_and_static_checks_passed']
    key='both_pass' if plain and rag else 'rag_only_pass' if rag else 'no_rag_only_pass' if plain else 'both_fail'
    rag_pairs[key].append(task)
report['v2_rag_paired_outcomes']=rag_pairs
reviewed = RUN/'reviewed_findings.json'
if reviewed.exists():
    # Reviewed diagnoses are kept separate from mechanically computed metrics.
    report.update(load(reviewed))
(RUN/'comparison_v1_v2.json').write_text(json.dumps(report,indent=2)+'\n')
ledger = load(RUN/'budget_ledger.json')
ledger['execution_estimate'] = cost
ledger['job'] = receipt
ledger['paid_compute_active'] = False
(RUN/'budget_ledger.json').write_text(json.dumps(ledger,indent=2)+'\n')
print(json.dumps({'v1':report['v1'],'v2':{arm:{k:v for k,v in report['v2'][arm].items() if k!='stages'} for arm in ['no_rag','with_rag']},'cost':cost},indent=2))
