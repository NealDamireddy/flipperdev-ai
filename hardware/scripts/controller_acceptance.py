"""Run the two milestone-3 acceptance objectives with an installed wheel.

The scratch workspace must contain the venv, sample objectives, source and cases.
This driver does not alter proposals, expectations, model replies, or verdicts.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--scratch', type=Path, required=True)
parser.add_argument('--evidence', type=Path, required=True)
parser.add_argument('--ufbt', type=Path, required=True)
parser.add_argument('--sdk-dir', type=Path, required=True)
parser.add_argument('--codex', required=True)
parser.add_argument('--model', required=True)
parser.add_argument('--port', required=True)
args = parser.parse_args()
env = {k:v for k,v in os.environ.items() if not k.startswith('CODEX_')
       and 'API_KEY' not in k and k not in ('PYTHONPATH','PYTHONHOME')}
cli = str(args.scratch / 'venv/bin/flipper-hw')
for name, objective, expected in [('positive','controller-counter.objective.json',0),
                                   ('negative','controller-counter-negative.objective.json',1)]:
    job = args.evidence / name
    commands = [('create',[cli,'controller-create',str(args.scratch/objective),'--controller-dir',str(job),
                           '--ufbt',str(args.ufbt),'--sdk-dir',str(args.sdk_dir)],0),
                ('run',[cli,'controller-run',str(job),'--codex',args.codex,'--model',args.model,'--port',args.port],expected)]
    for label, command, expected_code in commands:
        with (args.evidence/f'{name}-{label}.json').open('wb') as out, (args.evidence/f'{name}-{label}.stderr').open('wb') as err:
            result = subprocess.run(command,cwd=args.scratch,env=env,stdout=out,stderr=err)
        receipt={'command':command,'returncode':result.returncode,'expected_exit_code':expected_code}
        (args.evidence/f'{name}-{label}.command.json').write_text(json.dumps(receipt,indent=2)+'\n')
        payload=json.loads((args.evidence/f'{name}-{label}.json').read_text())
        print(name,label,result.returncode,payload.get('controller_state'),payload.get('test_verdict'),flush=True)
        if result.returncode!=expected_code:
            print(json.dumps(payload,indent=2),flush=True)
            raise SystemExit(1)

        if label == 'run':
            verdict = 'PASS' if name == 'positive' else 'FAIL'
            assert payload['controller_state'] == verdict
            assert payload['test_verdict'] == verdict
            assert payload['analysis'] is not None
            calls = payload['model_calls']
            assert [(c['phase'], c['state']) for c in calls] == [('proposal', 'DONE'), ('analysis', 'DONE')]
            proposal = json.loads((job / 'model-001' / 'response.json').read_text())
            if name == 'positive':
                assert proposal['steps'] and proposal['assertions']
