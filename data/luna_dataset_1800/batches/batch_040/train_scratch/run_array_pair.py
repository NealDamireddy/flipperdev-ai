#!/usr/bin/env python3
import hashlib,json,re,subprocess
from pathlib import Path
root=Path.cwd();fw=root/'Momentum-Firmware';trial=root/'data/luna_dataset_1800/host_oracle_trial';batch=root/'data/luna_dataset_1800/batches/batch_040';out=trial/'batch040_array_pair';out.mkdir(parents=True,exist_ok=False)
selected=root/'data/luna_dataset_1800/export_auto_c2d9afb60aacde7f/train.jsonl'
rows=[r for r in map(json.loads,selected.read_text().splitlines()) if r.get('candidate_id')=='b024_train_array_04']
rows += [r for r in map(json.loads,(batch/'train_candidates.jsonl').read_text().splitlines()) if r['seed']['candidate_id']=='b040_train_extend_array_hysteresis']
assert len(rows)==2
results=[]
for idx,row in enumerate(rows,1):
 seed=row.get('seed',row);cid=seed['candidate_id'];files=seed['exact_answer_files'];c_name=next(n for n in files if n.endswith('.c'));target=out/f'{idx:03d}_{cid}';target.mkdir()
 source=target/c_name;source.write_text(files[c_name]);(target/'application.fam').write_text(files['application.fam'])
 entry=re.search(r'entry_point\s*=\s*"([A-Za-z_]\w*)"',files['application.fam']).group(1)
 (target/'host_main.c').write_text(f'#include <stdint.h>\nextern int32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
 (target/'host_allocator.c').write_text('#include <stdlib.h>\nvoid* host_zero_malloc(size_t size) { return calloc(1U, size); }\n')
 sources=[str(source),str(target/'host_main.c'),str(target/'host_allocator.c'),str(fw/'lib/toolbox/simple_array.c')]
 if 'furi/core/string.h' in seed['source_paths']:sources.append(str(fw/'furi/core/string.c'))
 cmd=['clang','-std=c11','-D_POSIX_C_SOURCE=200809L','-D_DARWIN_C_SOURCE','-Dmalloc=host_zero_malloc','-O0','-g','-ffunction-sections','-fdata-sections','-Wno-unused-parameter',f'-Idata/luna_dataset_1800/host_oracle_trial/include',f'-Idata/luna_dataset_1800/host_oracle_trial/deps/mlib',f'-I{fw}',f'-I{fw/"furi"}',f'-I{fw/"lib"}',f'-I{fw/"lib/toolbox"}','-include','data/luna_dataset_1800/host_oracle_trial/include/core/common_defines.h','-include','furi.h','-include','strings.h','-include','math.h',*sources,'-Wl,-dead_strip','-lm','-o',str(target/'candidate')]
 comp=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
 res={'candidate_id':cid,'status':'compile_failed' if comp.returncode else None,'answer_c_sha256':hashlib.sha256(files[c_name].encode()).hexdigest(),'simple_array_source_sha256':hashlib.sha256((fw/'lib/toolbox/simple_array.c').read_bytes()).hexdigest(),'compile_returncode':comp.returncode,'compile_stderr':comp.stderr[:4000]}
 if comp.returncode==0:
  run=subprocess.run([str(target/'candidate')],capture_output=True,text=True,timeout=5);res.update(status='passed' if run.returncode==0 else 'runtime_failed',exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr)
 results.append(res);(target/'result.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
report={'schema_version':1,'scope':'Paired exact parent and feature extension C applications built with actual pinned SimpleArray/FuriString; zero-fill allocation wrapper corresponds to pinned pvPortMalloc contract. Not an SDK or firmware runtime test.','timeout_seconds':5,'allocator_basis':'furi/core/memmgr.c delegates to pvPortMalloc; furi/core/memmgr_heap.c clears returned allocation.','results':results,'status_counts':{s:sum(x['status']==s for x in results) for s in sorted({x['status'] for x in results})}}
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report['status_counts']),','.join(x['candidate_id']+':'+x['status'] for x in results))
