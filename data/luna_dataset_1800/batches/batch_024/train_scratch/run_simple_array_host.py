#!/usr/bin/env python3
"""Run exact SimpleArray app answers against pinned simple_array.c on host.

The pinned firmware's pvPortMalloc zero-fills returned allocations. A linker
malloc wrapper delegates to host calloc to reproduce only that allocator
contract; SimpleArray implementation and application source remain unmodified.
"""
import hashlib,json,re,subprocess,sys
from pathlib import Path
root=Path.cwd(); fw=root/'Momentum-Firmware'; trial=root/'data/luna_dataset_1800/host_oracle_trial'
batch=root/'data/luna_dataset_1800/batches/batch_024'; out=batch/'train_scratch/simple_array_host_allocator_contract_r2'
out.mkdir(parents=True,exist_ok=False)
rows=[json.loads(l) for l in (batch/'train_candidates.jsonl').read_text().splitlines() if 'array_' in l]
clang=subprocess.check_output(['clang','--version'],text=True).splitlines()[0]
results=[]
for idx,row in enumerate(rows,1):
    cid=row['seed']['candidate_id']; files=row['seed']['exact_answer_files']; c_name=next(n for n in files if n.endswith('.c'))
    target=out/f'{idx:03d}_{cid}'; target.mkdir()
    source=target/c_name; source.write_text(files[c_name])
    appfam=target/'application.fam'; appfam.write_text(files['application.fam'])
    entry=re.search(r'entry_point\s*=\s*"([A-Za-z_]\w*)"',files['application.fam']).group(1)
    (target/'host_main.c').write_text(f'#include <stdint.h>\nextern int32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
    (target/'host_allocator.c').write_text('#include <stdlib.h>\nvoid* host_zero_malloc(size_t size) { return calloc(1U, size); }\n')
    sources=[str(source),str(target/'host_main.c'),str(target/'host_allocator.c'),str(fw/'lib/toolbox/simple_array.c')]
    if 'furi/core/string.h' in row['seed']['source_paths']:
        sources.append(str(fw/'furi/core/string.c'))
    cmd=['clang','-std=c11','-D_POSIX_C_SOURCE=200809L','-D_DARWIN_C_SOURCE','-Dmalloc=host_zero_malloc','-O0','-g','-ffunction-sections','-fdata-sections','-Wno-unused-parameter',
         f'-I{trial/"include"}',f'-I{trial/"deps/mlib"}',f'-I{fw}',f'-I{fw/"furi"}',f'-I{fw/"lib"}',f'-I{fw/"lib/toolbox"}',
         '-include',str(trial/'include/core/common_defines.h'),'-include','furi.h','-include','strings.h','-include','math.h',*sources,'-Wl,-dead_strip','-lm','-o',str(target/'candidate')]
    comp=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
    r={'candidate_id':cid,'answer_files_sha256':hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'answer_c_sha256':hashlib.sha256(files[c_name].encode()).hexdigest(),'simple_array_source_sha256':hashlib.sha256((fw/'lib/toolbox/simple_array.c').read_bytes()).hexdigest(),'status':'compile_failed' if comp.returncode else None,'compile_command':cmd,'compile_returncode':comp.returncode,'compile_stdout':comp.stdout,'compile_stderr':comp.stderr[:4000]}
    if comp.returncode==0:
        try:
            run=subprocess.run([str(target/'candidate')],capture_output=True,text=True,timeout=5)
            r.update(status='passed' if run.returncode==0 else 'runtime_failed',exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr)
        except subprocess.TimeoutExpired as e:
            r.update(status='timeout',stdout=e.stdout,stderr=e.stderr)
    results.append(r)
    (target/'result.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
report={'schema_version':1,'scope':'Host compile/run of exact candidate app C and actual pinned SimpleArray source. Zero-fill allocator wrapper matches observed Furi pvPortMalloc behavior; no SimpleArray API or algorithm semantics are mocked.','platform':'macOS arm64','compiler':clang,'timeout_seconds':5,'allocator_basis':'furi/core/memmgr.c malloc delegates to pvPortMalloc; furi/core/memmgr_heap.c zeroes the returned allocation before returning.','results':results,'status_counts':{k:sum(1 for r in results if r['status']==k) for k in sorted({r['status'] for r in results})}}
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report['status_counts']),','.join(r['candidate_id']+':'+r['status'] for r in results))
