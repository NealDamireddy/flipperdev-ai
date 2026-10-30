import json, hashlib, subprocess
from pathlib import Path
ROOT=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero')
BATCH=ROOT/'data/luna_dataset_1800/batches/batch_039'
SUPPORT=ROOT/'data/luna_dataset_1800/host_oracle_trial/bitbuffer_support'
OUT=SUPPORT/'build'; OUT.mkdir(exist_ok=True)
rows=[json.loads(l) for l in (BATCH/'candidates.jsonl').read_text().splitlines()]
compiler=subprocess.run(['clang','--version'],text=True,capture_output=True,check=True).stdout.splitlines()[0]
results=[]
for row in rows:
 cid=row['id']; seed=row['seed']; c_name=next(n for n in seed['exact_answer_files'] if n.endswith('.c'))
 code=seed['exact_answer_files'][c_name]
 app=SUPPORT/f'{cid}.c'; app.write_text(code)
 wrapper=SUPPORT/'entry.c'; wrapper.write_text(f'#include <stdint.h>\nint32_t {cid}_app(void*);\nint main(void) {{ return {cid}_app(0); }}\n')
 if 'bit_buffer' in seed['task_family']:
  lib=ROOT/'Momentum-Firmware/lib/toolbox/bit_buffer.c'
 elif 'bit_lib' in seed['task_family']:
  lib=ROOT/'Momentum-Firmware/lib/bit_lib/bit_lib.c'
 else:
  lib=ROOT/'Momentum-Firmware/lib/datetime/datetime.c'
 binary=OUT/cid
 cmd=['clang','-std=c11','-Wall','-Wextra','-Werror','-O0','-I'+str(SUPPORT/'include'),'-I'+str(ROOT/'Momentum-Firmware'),str(app),str(wrapper),str(lib),'-o',str(binary)]
 built=subprocess.run(cmd,text=True,capture_output=True)
 if built.returncode:
  results.append({'id':cid,'compile':'failed','compile_returncode':built.returncode,'stderr':built.stderr})
  continue
 ran=subprocess.run([str(binary)],text=True,capture_output=True)
 results.append({'id':cid,'compile':'passed','run':'passed' if ran.returncode==0 else 'failed','run_returncode':ran.returncode,'stdout':ran.stdout,'stderr':ran.stderr,'actual_source_sha256':hashlib.sha256(lib.read_bytes()).hexdigest(),'candidate_c_sha256':hashlib.sha256(code.encode()).hexdigest()})
report={'schema_version':1,'scope':'Compile/run each Batch 039 application C answer against actual pinned BitBuffer, BitLib, or DateTime implementation; only furi assert/macro host shim provided.','source_commit':'d3f89dfe2ef6b01839201598e9be1590cba80322','platform':'macOS host','compiler':compiler,'mocked_library_behavior':False,'support_shims':['bitbuffer_support/include/furi.h: assert/UNUSED/FURI_BIT/furi_crash macro definitions','bitbuffer_support/include/core/check.h: includes host furi shim'],'results':results,'all_passed':all(r.get('run')=='passed' for r in results)}
(SUPPORT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'all_passed':report['all_passed'],'results':results},indent=2))
