"""Verify final files separately, without adding a model turn or changing the run score."""
import argparse,json,shutil
from pathlib import Path
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.build_workflow import BuildWorkflowExecutor
from flipperdev.harness.model_contract import NormalizedToolCall
p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--include-passed',action='store_true');p.add_argument('--suite',type=Path);a=p.parse_args()
raw=json.loads((a.root/'protocol.json').read_text())['suite']
if a.suite:
    raw=json.loads(a.suite.read_text());raw['driver']=str((a.suite.resolve().parent/raw['driver']).resolve())
suite=BehaviorSuite.model_validate(raw)
for run in sorted((a.root/'runs').glob('*')):
    if not (run/'result.json').exists():continue
    result=json.loads((run/'result.json').read_text())
    if result['verified_success'] and not a.include_passed:continue
    out=a.root/'post_run_verification'/run.name
    if out.exists():continue
    out.mkdir(parents=True)
    shutil.copytree(run/'workspace',out/'workspace')
    ex=BuildWorkflowExecutor(out/'workspace',behavior_suite=suite,evidence_dir=out/'evidence',frontier=None,enable_rag=False,use_dense_rag=False)
    build=ex.execute_tool_call(NormalizedToolCall(call_id='offline-build',tool_name='compile_with_ufbt',arguments={}))
    behavior=ex.verify_behavior()
    record={'original_run_status':result['stop_reason'],'separate_offline_verification':True,'model_turns_added':0,'source_edits':False,'build':build.model_dump(mode='json'),'behavior':behavior}
    (out/'result.json').write_text(json.dumps(record,indent=2))
    print(run.name,'build',bool(ex.last_build_result and ex.last_build_result.get('success')),'behavior',behavior['passed'],flush=True)
