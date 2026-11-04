"""Fresh cloud tests of controller-owned verification with optional subscription Astra."""
import argparse,hashlib,json,subprocess,sys,time,urllib.request,urllib.error
from functools import partial
from pathlib import Path
from flipperdev.harness.agent_loop import AgentBudgetConfig,CodingTaskSpec,FlipperCodingAgent
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.codex_subscription import CodexSubscriptionAdapter
from comparison import LoggedAdapter,ARMS,CONTRACT,SIMPLE

ROOT=Path(__file__).resolve().parents[2]
CASES=['gauge_detailed','gauge_short','repair_event_semantics']

def prepare(out):
    out.mkdir(parents=True,exist_ok=True)
    raw=json.loads((ROOT/'examples/build_workflow/gauge/draw_suite.json').read_text());raw['driver']=str((ROOT/'examples/build_workflow/gauge'/raw['driver']).resolve())
    original=json.loads((ROOT/'examples/build_workflow/gauge/task.json').read_text())
    contract=CONTRACT.replace('Do not overwrite existing files: read_file then patch_file with its current SHA256. Compile and run behavior tests before completing.','Use write_source for C/header edits; controller handles compilation and tests.')
    original['user_prompt']=original['user_prompt'].split('\nAcceptance interface:')[0]+'\n'+contract
    original['required_c_symbols']=list(dict.fromkeys(original['required_c_symbols']+['gauge_draw']))
    original['sdk_headers']=list(dict.fromkeys(original['sdk_headers']+['applications/services/gui/canvas.h','targets/f7/furi_hal/furi_hal_resources.h','furi/core/base.h']))
    original['require_behavior']=True
    protocol={'cases':CASES,'task':original,'short_prompt':SIMPLE+'\n'+contract,'suite':raw,'budget':dict(max_iterations=10,max_tool_calls=25,max_repair_iterations=7,max_total_tokens=160000,max_output_tokens_per_turn=3072),'frontier':'gpt-6-astra via subscription','app_id':'gui_gauge','purpose':'End-to-end engineering validation, not a single-variable causal comparison with prior runs. Setup, tools, context, verification schedule and oracle changed.','previous_comparison_spend_usd':8.628422945339322,'additional_cap_usd':20,'physical_device_tested':False}
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')


def one(out,case):
    protocol=json.loads((out/'protocol.json').read_text());folder=out/'runs'/case
    folder.mkdir(parents=True,exist_ok=False)
    task=CodingTaskSpec.model_validate(protocol['task'])
    if case=='gauge_short':task=task.model_copy(update={'user_prompt':protocol['short_prompt']})
    if case=='repair_event_semantics':
        source=ROOT/'docs/evidence/retrieval_comparison_20261104/C_fixed_packet_1'
        task=task.model_copy(update={'task_kind':'repair','initial_files':{n:(source/n).read_text() for n in ('main.c','application.fam')},'user_prompt':'Repair the existing application to satisfy all of these requirements:\n'+task.user_prompt})
    suite=BehaviorSuite.model_validate(protocol['suite']);budget=AgentBudgetConfig(**protocol['budget'])
    (folder/'run_protocol.json').write_text(json.dumps({'task':task.model_dump(mode='json'),'budget':budget.model_dump(),'start_unix':time.time(),'harness_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src/flipperdev/harness').glob('*.py')}},indent=2))
    adapter=LoggedAdapter(folder/'model_turns',ARMS['B_grounded'])
    factory=partial(ControllerWorkflowExecutor,app_id=protocol['app_id'],behavior_suite=suite,evidence_dir=folder/'evidence',frontier=CodexSubscriptionAdapter())
    try:
        result=FlipperCodingAgent(adapter,budget=budget,executor_factory=factory,enable_rag=True,use_dense_rag=False).run_task(task,folder/'workspace',folder/'evidence')
        (folder/'result.json').write_text(result.model_dump_json(indent=2));print(case,result.stop_reason.value,result.verified_success,'turns',result.iterations_used,'tokens',result.total_prompt_tokens,'frontier',result.frontier_calls,flush=True)
    except Exception as exc:
        (folder/'error.json').write_text(json.dumps({'type':type(exc).__name__,'detail':str(exc)}));print(case,type(exc).__name__,str(exc),flush=True)


def batch(out,cloud,prefix):
    started=time.time();last=None
    intent=json.loads((cloud/'submit_intent.json').read_text());submission_deadline=intent['submitted_unix']+intent['max_running_seconds']-90
    while time.time()-started<1800:
        try:
            with urllib.request.urlopen('http://127.0.0.1:8766/health',timeout=60) as response:state=json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429,500,502,503,504):raise
            print('Transient readiness HTTP failure; retrying',exc.code,flush=True);time.sleep(5);continue
        except (TimeoutError,urllib.error.URLError,ConnectionError):
            print('Transient readiness transport failure; retrying within startup deadline',flush=True);time.sleep(5);continue
        if state.get('state')!=last:print(state.get('state'),flush=True);last=state.get('state')
        if last=='ready':break
        if last in ('failed','stopped','expired'):raise RuntimeError(str(state))
        time.sleep(10)
    else:raise TimeoutError('Serving startup deadline')
    deadline=min(state['expires_unix']-180,submission_deadline)
    for case in CASES:
        if time.time()>deadline-300:print('Reserved shutdown margin reached',flush=True);break
        subprocess.run([sys.executable,__file__,'one','--out',str(out),'--case',case],check=True,timeout=min(1200,max(1,deadline-time.time())))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','one','batch']);p.add_argument('--out',type=Path,required=True);p.add_argument('--case',choices=CASES);p.add_argument('--cloud',type=Path);p.add_argument('--prefix');a=p.parse_args()
    if a.mode=='prepare':prepare(a.out)
    elif a.mode=='one':one(a.out,a.case)
    else:batch(a.out,a.cloud,a.prefix)
