"""Extract evidence-linked stalls from live workflow traces without model grading."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();runs=[]
for path in sorted(a.root.glob('runs/*/result.json')):
 result=json.loads(path.read_text());trace=path.parent/'evidence/trace.jsonl';steps=[]
 for line in trace.read_text().splitlines():
  r=json.loads(line);proposal=r['model_proposal'];actions=r['harness_actions'];observations=r['environment_observations'];out=r['verified_outcome']
  steps.append({'step':r['step_index'],'model_termination':proposal.get('termination_reason'),'prompt_tokens':proposal.get('usage',{}).get('prompt_tokens'),'actions':actions,'observations':observations,'verified':out['verified_pass'],'notes':out['verification_notes']})
 runs.append({'run':path.parent.name,'result':result,'steps':steps})
out=a.root/'workflow_findings.json';out.write_text(json.dumps(runs,indent=2));print(out)
