#!/usr/bin/env python3
import argparse, hashlib, json, pathlib, re, subprocess, sys
root=pathlib.Path.cwd(); fw=root/'Momentum-Firmware'; trial=root/'data/luna_dataset_1800/host_oracle_trial'
ap=argparse.ArgumentParser(); ap.add_argument('--candidates',required=True); ap.add_argument('--output',required=True); a=ap.parse_args()
out=pathlib.Path(a.output); out.mkdir(parents=True,exist_ok=False)
rows=[json.loads(l) for l in pathlib.Path(a.candidates).read_text().splitlines() if l.strip()]; results=[]
for idx,row in enumerate(rows,1):
 seed=row.get('seed',row); cid=seed['candidate_id']; files=seed['exact_answer_files']; c_name=next(n for n in files if n.endswith('.c')); d=out/f'{idx:03d}_{cid}'; d.mkdir()
 src=d/c_name; src.write_text(files[c_name]); fam=d/'application.fam'; fam.write_text(files['application.fam'])
 entry=re.search(r'entry_point\s*=\s*"([A-Za-z_]\w*)"',files['application.fam']).group(1)
 main=d/'host_main.c'; main.write_text(f'#include <stdint.h>\nextern int32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
 allocator=d/'host_allocator.c'; allocator.write_text('#include <stdlib.h>\nvoid* host_zero_malloc(size_t size) { return calloc(1U, size); }\n')
 sources=[str(src),str(main),str(allocator),str(fw/'lib/toolbox/simple_array.c')]
 if 'furi/core/string.h' in seed['source_paths']: sources.append(str(fw/'furi/core/string.c'))
 cmd=['clang','-std=c11','-D_POSIX_C_SOURCE=200809L','-D_DARWIN_C_SOURCE','-Dmalloc=host_zero_malloc','-O0','-g','-ffunction-sections','-fdata-sections','-Wno-unused-parameter',f'-I{trial/"include"}',f'-I{trial/"deps/mlib"}',f'-I{fw}',f'-I{fw/"furi"}',f'-I{fw/"lib"}',f'-I{fw/"lib/toolbox"}','-include',str(trial/'include/core/common_defines.h'),'-include','furi.h','-include','strings.h','-include','math.h',*sources,'-Wl,-dead_strip','-lm','-o',str(d/'candidate')]
 comp=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
 res={'candidate_id':cid,'answer_sha256':hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'answer_c_sha256':hashlib.sha256(files[c_name].encode()).hexdigest(),'source_hashes':{p:hashlib.sha256((fw/p).read_bytes()).hexdigest() for p in ['lib/toolbox/simple_array.c','furi/core/string.c'] if p in seed['source_paths'] or p.endswith('simple_array.c')},'compile_returncode':comp.returncode,'compile_stderr':comp.stderr[:3000],'status':'compile_failed' if comp.returncode else None}
 if comp.returncode==0:
  try:
   run=subprocess.run([str(d/'candidate')],capture_output=True,text=True,timeout=5); res.update(status='passed' if run.returncode==0 else 'runtime_failed',exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr)
  except subprocess.TimeoutExpired as e: res.update(status='timeout',stdout=e.stdout,stderr=e.stderr)
 results.append(res); (d/'result.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(cid,res['status'],res.get('exit_code',''))
report={'schema_version':1,'scope':'Exact accepted base answer and full feature-extension app against pinned SimpleArray and FuriString implementations. The malloc wrapper delegates to calloc to reproduce pinned pvPortMalloc zero-fill behavior; source/library semantics are not mocked.','allocator_basis':'furi/core/memmgr.c malloc delegates to pvPortMalloc; furi/core/memmgr_heap.c zeroes the returned allocation.','timeout_seconds':5,'compiler':subprocess.check_output(['clang','--version'],text=True).splitlines()[0],'results':results}
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
