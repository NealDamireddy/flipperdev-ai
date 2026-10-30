#!/usr/bin/env python3
"""Compile/run accepted stand-alone pure-memory rows from two frozen releases."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
TRIAL = pathlib.Path(__file__).resolve().parent
FW = ROOT / 'Momentum-Firmware'
OUT = TRIAL / 'accepted_apps'
OUT.mkdir(exist_ok=True)

RELEASES = [
    (ROOT / 'data/luna_dataset_1800/batches/batch_011/revision3/run/release', ['validation', 'test']),
    (ROOT / 'data/luna_dataset_1800/batches/batch_014/revision2/run/release', ['test']),
    (ROOT / 'data/luna_dataset_1800/batches/batch_015/run/release', ['validation', 'test']),
]
EXPECTED_FAMILIES = {
    'scale_bit_lib_field_serialization',
    'scale_datetime_calendar_conversion',
    'scale_flipper_format_memory_records',
}

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()

def source_hash(path):
    return sha256_bytes((FW / path).read_bytes())

def invoke(args, *, timeout=None):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)

def main():
    clang_version = invoke(['clang', '--version']).stdout.splitlines()[0]
    includes = [
        f'-I{TRIAL / "include"}',
        f'-I{TRIAL / "deps/mlib"}',
        f'-I{FW}', f'-I{FW / "furi"}', f'-I{FW / "lib"}',
        f'-I{FW / "lib/flipper_format"}', f'-I{FW / "applications/services"}',
    ]
    base = ['clang', '-std=c11', '-O0', '-g', '-ffunction-sections', '-fdata-sections',
            '-Wno-unused-parameter', '-include', str(TRIAL / 'include/core/common_defines.h'), *includes]
    format_objects = [TRIAL / 'build' / n for n in (
        'flipper_format.o', 'flipper_format_stream.o', 'stream.o', 'string_stream.o', 'furi_string.o')]
    format_objects.extend([TRIAL / 'build' / 'hex.o', TRIAL / 'build' / 'strint.o'])
    results = []
    for release, splits in RELEASES:
        for split in splits:
            data_path = release / f'{split}.jsonl'
            if not data_path.exists():
                continue
            for line in data_path.read_text().splitlines():
                row = json.loads(line)
                if not row.get('accepted') or row.get('task_family') not in EXPECTED_FAMILIES:
                    continue
                cid = row['candidate_id']
                answers = row['exact_answer_files']
                c_name = next((name for name in answers if name.endswith('.c')), None)
                if not c_name:
                    results.append({'candidate_id': cid, 'status': 'not_run', 'reason': 'no C answer file'})
                    continue
                entry_text = answers.get('application.fam', '')
                match = re.search(r'entry_point\s*=\s*"([^"]+)"', entry_text)
                if not match:
                    results.append({'candidate_id': cid, 'status': 'not_run', 'reason': 'entry point not parsed'})
                    continue
                entry = match.group(1)
                row_dir = OUT / cid
                row_dir.mkdir(exist_ok=True)
                source_file = row_dir / 'main.c'
                wrapper_file = row_dir / 'host_main.c'
                exe = row_dir / 'app'
                source_file.write_text(answers[c_name])
                wrapper_file.write_text(
                    '#include <stdint.h>\n#include <stddef.h>\n'
                    f'extern int32_t {entry}(void*);\n'
                    f'int main(void) {{ return {entry}(NULL); }}\n'
                )
                compile_args = [*base]
                objects = []
                if row['task_family'] == 'scale_flipper_format_memory_records':
                    objects = [str(path) for path in format_objects]
                elif row['task_family'] == 'scale_bit_lib_field_serialization':
                    obj = row_dir / 'bit_lib.o'
                    comp = invoke([*base, '-c', str(FW / 'lib/bit_lib/bit_lib.c'), '-o', str(obj)], timeout=15)
                    if comp.returncode:
                        results.append({'candidate_id': cid, 'status': 'compile_failed', 'stage': 'library',
                                        'returncode': comp.returncode, 'stderr': comp.stderr[:3000]})
                        continue
                    objects = [str(obj)]
                elif row['task_family'] == 'scale_datetime_calendar_conversion':
                    obj = row_dir / 'datetime.o'
                    comp = invoke([*base, '-c', str(FW / 'lib/datetime/datetime.c'), '-o', str(obj)], timeout=15)
                    if comp.returncode:
                        results.append({'candidate_id': cid, 'status': 'compile_failed', 'stage': 'library',
                                        'returncode': comp.returncode, 'stderr': comp.stderr[:3000]})
                        continue
                    objects = [str(obj)]
                compile_result = invoke([*base, str(source_file), str(wrapper_file), *objects,
                                         '-Wl,-dead_strip', '-o', str(exe)], timeout=15)
                if compile_result.returncode:
                    results.append({'candidate_id': cid, 'status': 'compile_failed', 'stage': 'app',
                                    'returncode': compile_result.returncode,
                                    'stderr': compile_result.stderr[:5000],
                                    'answer_sha256': row.get('answer_sha256')})
                    (row_dir / 'compile.stderr').write_text(compile_result.stderr)
                    continue
                try:
                    run = invoke([str(exe)], timeout=5)
                    status = 'passed' if run.returncode == 0 else 'runtime_failed'
                    result = {'candidate_id': cid, 'status': status, 'returncode': run.returncode,
                              'stdout': run.stdout[:2000], 'stderr': run.stderr[:2000]}
                except subprocess.TimeoutExpired as exc:
                    result = {'candidate_id': cid, 'status': 'timeout',
                              'stdout': (exc.stdout or b'').decode(errors='replace')[:2000] if isinstance(exc.stdout, bytes) else (exc.stdout or '')[:2000],
                              'stderr': (exc.stderr or b'').decode(errors='replace')[:2000] if isinstance(exc.stderr, bytes) else (exc.stderr or '')[:2000]}
                runtime_sources = (
                    ['lib/flipper_format/flipper_format.c', 'lib/flipper_format/flipper_format_stream.c', 'lib/toolbox/stream/stream.c', 'lib/toolbox/stream/string_stream.c', 'furi/core/string.c', 'lib/toolbox/hex.c', 'lib/toolbox/strint.c'] if row['task_family'] == 'scale_flipper_format_memory_records' else
                    ['lib/bit_lib/bit_lib.c'] if row['task_family'] == 'scale_bit_lib_field_serialization' else
                    ['lib/datetime/datetime.c'])
                result.update({'family': row['task_family'], 'split': row['split'],
                               'answer_sha256': row.get('answer_sha256'),
                               'c_answer_sha256': sha256_bytes(answers[c_name].encode()),
                               'bound_source_hashes': row.get('sha256_hashes', {}),
                               'actual_runtime_libraries': runtime_sources,
                               'runtime_library_sha256': {path: source_hash(path) for path in runtime_sources}})
                results.append(result)
                (row_dir / 'run.json').write_text(json.dumps(result, indent=2) + '\n')
    summary = {
        'status': 'completed', 'host': 'macOS arm64', 'compiler': clang_version,
        'per_app_timeout_seconds': 5,
        'scope': 'accepted memory-only standalone C answers from batch_011 revision3, batch_014 revision2, and batch_015 current release; no hardware, UI, filesystem, network, or firmware execution',
        'results': results,
        'counts': {key: sum(r['status'] == key for r in results) for key in ('passed','runtime_failed','timeout','compile_failed','not_run')},
    }
    (OUT / 'report.json').write_text(json.dumps(summary, indent=2) + '\n')
    for result in results:
        print(result.get('candidate_id'), result['status'], result.get('returncode', ''))
    print('counts', summary['counts'])
    return 0 if not summary['counts']['compile_failed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
