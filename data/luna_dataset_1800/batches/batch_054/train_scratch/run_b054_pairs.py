#!/usr/bin/env python3
"""Run exact parent/extension C apps against pinned SimpleArray and FuriString."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path.cwd()
FW = ROOT / 'Momentum-Firmware'
TRIAL = ROOT / 'data/luna_dataset_1800/host_oracle_trial'
INPUT = ROOT / 'data/luna_dataset_1800/batches/batch_054/train_scratch/host_pairs.jsonl'
OUT = TRIAL / 'b054_membership_pair_r1'
OUT.mkdir(parents=True, exist_ok=False)
rows = [json.loads(line) for line in INPUT.read_text().splitlines() if line.strip()]
results = []
for index, row in enumerate(rows, 1):
    seed = row.get('seed', row)
    cid = seed['candidate_id']
    files = seed['exact_answer_files']
    c_name = next(name for name in files if name.endswith('.c'))
    app_dir = OUT / f'{index:03d}_{cid}'
    app_dir.mkdir()
    source = app_dir / c_name
    source.write_text(files[c_name])
    (app_dir / 'application.fam').write_text(files['application.fam'])
    entry = re.search(r'entry_point\s*=\s*"([A-Za-z_]\w*)"', files['application.fam']).group(1)
    host_main = app_dir / 'host_main.c'
    host_main.write_text(f'#include <stdint.h>\nextern int32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
    allocator = app_dir / 'host_allocator.c'
    allocator.write_text('#include <stdlib.h>\nvoid* host_zero_malloc(size_t size) { return calloc(1U, size); }\n')
    sources = [source, host_main, allocator, FW / 'lib/toolbox/simple_array.c', FW / 'furi/core/string.c']
    command = [
        'clang', '-std=c11', '-D_POSIX_C_SOURCE=200809L', '-D_DARWIN_C_SOURCE', '-Dmalloc=host_zero_malloc',
        '-O0', '-g', '-ffunction-sections', '-fdata-sections', '-Wno-unused-parameter',
        f'-I{TRIAL / "include"}', f'-I{TRIAL / "deps/mlib"}', f'-I{FW}', f'-I{FW / "furi"}',
        f'-I{FW / "lib"}', f'-I{FW / "lib/toolbox"}', '-include', str(TRIAL / 'include/core/common_defines.h'),
        '-include', 'furi.h', '-include', 'strings.h', '-include', 'math.h', *map(str, sources),
        '-Wl,-dead_strip', '-lm', '-o', str(app_dir / 'candidate'),
    ]
    compiled = subprocess.run(command, capture_output=True, text=True, timeout=30)
    result = {
        'candidate_id': cid,
        'answer_files_sha256': hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'answer_c_sha256': hashlib.sha256(files[c_name].encode()).hexdigest(),
        'simple_array_source_sha256': hashlib.sha256((FW / 'lib/toolbox/simple_array.c').read_bytes()).hexdigest(),
        'furi_string_source_sha256': hashlib.sha256((FW / 'furi/core/string.c').read_bytes()).hexdigest(),
        'compile_returncode': compiled.returncode,
        'compile_stdout': compiled.stdout,
        'compile_stderr': compiled.stderr[:4000],
        'compile_command': list(map(str, command)),
    }
    if compiled.returncode:
        result.update(status='compile_failed')
    else:
        try:
            run = subprocess.run([str(app_dir / 'candidate')], capture_output=True, text=True, timeout=5)
            result.update(status='passed' if run.returncode == 0 else 'runtime_failed', exit_code=run.returncode, stdout=run.stdout, stderr=run.stderr)
        except subprocess.TimeoutExpired as exc:
            result.update(status='timeout', stdout=exc.stdout, stderr=exc.stderr)
    results.append(result)
    (app_dir / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
report = {
    'schema_version': 1,
    'scope': 'Exact parent and extension C answers compiled/run against actual pinned SimpleArray and FuriString implementations. The only allocator adaptation uses calloc to match pinned pvPortMalloc zero-fill behavior; no SimpleArray semantics are mocked.',
    'host': 'macOS arm64',
    'compiler': subprocess.check_output(['clang', '--version'], text=True).splitlines()[0],
    'input_path': str(INPUT),
    'input_sha256': hashlib.sha256(INPUT.read_bytes()).hexdigest(),
    'timeout_seconds': 5,
    'allocator_basis': 'Pinned furi/core/memmgr.c delegates to pvPortMalloc; pinned furi/core/memmgr_heap.c zero-fills allocations.',
    'results': results,
    'status_counts': {status: sum(item['status'] == status for item in results) for status in sorted({item['status'] for item in results})},
}
(OUT / 'report.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps(report['status_counts'], sort_keys=True))
for item in results:
    print(item['candidate_id'], item['status'], item.get('exit_code'))
