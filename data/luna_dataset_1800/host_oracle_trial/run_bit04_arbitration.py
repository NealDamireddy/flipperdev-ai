#!/usr/bin/env python3
"""Run the exact original and revision-2 b015_val_bit_04 C answers."""
import hashlib
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[3]
TRIAL = pathlib.Path(__file__).resolve().parent
FW = ROOT / 'Momentum-Firmware'
OUT = TRIAL / 'bit04_arbitration'
OUT.mkdir(exist_ok=True)

ROWS = [
    ('original', ROOT / 'data/luna_dataset_1800/batches/batch_015/holdout_candidates.jsonl'),
    ('revision2', ROOT / 'data/luna_dataset_1800/batches/batch_015/holdout_candidates_revision2.jsonl'),
]

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def load_row(path: pathlib.Path) -> dict:
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row.get('seed', {}).get('candidate_id') == 'b015_val_bit_04':
            return row
    raise RuntimeError(f'candidate not found in {path}')

def main():
    summaries = []
    for variant, path in ROWS:
        row = load_row(path)
        seed = row['seed']
        code = seed['exact_answer_files']['main.c']
        app_name = 'b015_val_bit_04_main'
        if not re.search(r'int32_t\s+(b015_val_bit_04_main)\s*\(', code):
            raise RuntimeError(f'entry point missing in {variant}')
        directory = OUT / variant
        directory.mkdir(exist_ok=True)
        cfile = directory / 'exact_main.c'
        wrapper = directory / 'wrapper.c'
        exe = directory / 'exact_candidate'
        cfile.write_text(code)
        wrapper.write_text(f'#include <stddef.h>\n#include <stdint.h>\nextern int32_t {app_name}(void*);\nint main(void) {{ return {app_name}(NULL); }}\n')
        command = [
            'clang', '-std=c11', '-O0', '-g',
            f'-I{TRIAL / "include"}', f'-I{TRIAL / "deps/mlib"}', f'-I{FW}', f'-I{FW / "furi"}', f'-I{FW / "lib"}',
            '-include', str(TRIAL / 'include/core/common_defines.h'),
            str(cfile), str(wrapper), str(FW / 'lib/bit_lib/bit_lib.c'), '-o', str(exe),
        ]
        compile_result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        record = {
            'variant': variant,
            'candidate_id': seed['candidate_id'],
            'candidate_source_file': str(path.relative_to(ROOT)),
            'exact_c_sha256': sha(code.encode()),
            'answer_files_sha256': sha(json.dumps(seed['exact_answer_files'], sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()),
            'source_sha256_hashes': seed['sha256_hashes'],
            'bit_lib_c_sha256': sha((FW / 'lib/bit_lib/bit_lib.c').read_bytes()),
            'compile_command': command,
            'compile_returncode': compile_result.returncode,
            'compile_stderr': compile_result.stderr[:3000],
        }
        if compile_result.returncode:
            record['status'] = 'compile_failed'
        else:
            try:
                run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
                record.update({'run_returncode': run.returncode, 'stdout': run.stdout,
                               'stderr': run.stderr[:3000],
                               'status': 'passed' if run.returncode == 0 else 'assertion_or_runtime_failed'})
            except subprocess.TimeoutExpired as exc:
                record['status'] = 'timeout'
                record['stdout'] = (exc.stdout or b'').decode(errors='replace') if isinstance(exc.stdout, bytes) else (exc.stdout or '')
                record['stderr'] = (exc.stderr or b'').decode(errors='replace') if isinstance(exc.stderr, bytes) else (exc.stderr or '')
        (directory / 'result.json').write_text(json.dumps(record, indent=2) + '\n')
        summaries.append(record)
    report = {
        'purpose': 'Exact original versus exact revision-2 b015_val_bit_04 arbitration using the pinned bit_lib.c implementation; no source edits or simplified probe substituted.',
        'host': 'macOS arm64',
        'per_app_timeout_seconds': 5,
        'results': summaries,
    }
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    for row in summaries:
        print(row['variant'], row['status'], row.get('run_returncode'))

if __name__ == '__main__':
    main()
