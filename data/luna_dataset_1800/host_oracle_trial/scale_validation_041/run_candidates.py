import json,hashlib,subprocess
from pathlib import Path
ROOT=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero');B=ROOT/'data/luna_dataset_1800/batches/batch_041';S=ROOT/'data/luna_dataset_1800/host_oracle_trial/scale_validation_041';O=S/'build';O.mkdir(exist_ok=True)
rows=[json.loads(l) for l in (B/'candidates.jsonl').read_text().splitlines()];results=[];compiler=subprocess.run(['clang','--version'],capture_output=True,text=True,check=True).stdout.splitlines()[0]
for r in rows:
 cid=r['id'];seed=r['seed'];cfile=next(n for n in seed['exact_answer_files'] if n.endswith('.c'));app=S/f'{cid}.c';app.write_text(seed['exact_answer_files'][cfile]);wrap=S/'entry.c';wrap.write_text(f'#include <stdint.h>\nint32_t {cid}_app(void*);\nint main(void) {{ return {cid}_app(0); }}\n')
 source=seed['source_paths'][1];lib=ROOT/'Momentum-Firmware'/source
 cmd=['clang','-std=c11','-Wall','-Wextra','-Werror','-O0','-I'+str(S/'include'),'-I'+str(ROOT/'Momentum-Firmware'),str(app),str(wrap),str(lib),'-o',str(O/cid)]
 build=subprocess.run(cmd,capture_output=True,text=True)
 if build.returncode:results.append({'id':cid,'compile':'failed','stderr':build.stderr});continue
 run=subprocess.run([str(O/cid)],capture_output=True,text=True)
 results.append({'id':cid,'compile':'passed','run':'passed' if run.returncode==0 else 'failed','run_returncode':run.returncode,'stdout':run.stdout,'stderr':run.stderr,'candidate_c_sha256':hashlib.sha256(app.read_bytes()).hexdigest(),'pinned_implementation_sha256':hashlib.sha256(lib.read_bytes()).hexdigest()})
report={'schema_version':1,'scope':'Compile and run each Batch 041 answer against the actual pinned implementation for its target family. Host shims only map Furi assertions and the FURI_BIT macro.','commit':'d3f89dfe2ef6b01839201598e9be1590cba80322','platform':'macOS host','compiler':compiler,'library_behavior_mocked':False,'results':results,'all_passed':all(x.get('run')=='passed' for x in results)}
(S/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'all_passed':report['all_passed'],'results':results},indent=2))
