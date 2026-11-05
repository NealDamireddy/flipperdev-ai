"""Run one real workflow against the temporary cloud Qwen gateway and Astra."""
import argparse
from functools import partial
import json
import hashlib
from pathlib import Path
import time
from flipperdev.harness.agent_loop import FlipperCodingAgent, CodingTaskSpec, AgentBudgetConfig
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.build_workflow import BuildWorkflowExecutor
from flipperdev.harness.chat_endpoint import ChatEndpointAdapter
from flipperdev.harness.codex_subscription import CodexSubscriptionAdapter

p=argparse.ArgumentParser();p.add_argument('--example',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--tokens',type=int,default=64000);p.add_argument('--iterations',type=int,default=12);p.add_argument('--no-rag',action='store_true');p.add_argument('--recovery-reason',type=Path);a=p.parse_args()
if a.out.exists():raise ValueError('Use a fresh run directory to preserve evidence')
a.out.mkdir(parents=True)
task=CodingTaskSpec.model_validate_json((a.example/'task.json').read_text()).model_copy(update={'require_behavior':True})
raw=json.loads((a.example/'suite.json').read_text());raw['driver']=(a.example/raw['driver']).resolve();suite=BehaviorSuite.model_validate(raw)
budget=AgentBudgetConfig(max_total_tokens=a.tokens,max_iterations=a.iterations,max_tool_calls=40,max_repair_iterations=8)
(a.out/'protocol.json').write_text(json.dumps({'task':task.model_dump(mode='json'),'suite':suite.model_dump(mode='json'),'budget':budget.model_dump(),'primary_model':'flipper-tuned','endpoint':'http://127.0.0.1:8766/v1','frontier_model':'gpt-6-astra','frontier_auth':'ChatGPT subscription','rag':not a.no_rag,'started_unix':time.time(),'harness_source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('src/flipperdev/harness').glob('*.py')}},indent=2))
def factory(*args,**kwargs):
 executor=BuildWorkflowExecutor(*args,behavior_suite=suite,evidence_dir=a.out/'evidence',frontier=CodexSubscriptionAdapter(),**kwargs)
 if a.recovery_reason:
  original=executor.prepare_context
  def prepare(task):
   context=original(task)
   reason=a.recovery_reason.read_text()
   (a.out/'recovery_reason.txt').write_text(reason)
   advice=executor.request_frontier_help(task,reason)
   return context+'\nFRONTIER RECOVERY ADVISORY (from the observed earlier stall; not acceptance evidence):\n'+json.dumps(advice)
  executor.prepare_context=prepare
 return executor
agent=FlipperCodingAgent(ChatEndpointAdapter('http://127.0.0.1:8766/v1','flipper-tuned',qwen=True,timeout=290),budget=budget,executor_factory=factory,enable_rag=not a.no_rag,use_dense_rag=False)
try:
 result=agent.run_task(task,a.out/'workspace',a.out/'evidence')
 (a.out/'result.json').write_text(result.model_dump_json(indent=2));print(result.model_dump_json(indent=2),flush=True)
except Exception as e:
 (a.out/'error.json').write_text(json.dumps({'type':type(e).__name__,'detail':str(e)}));raise
