#!/usr/bin/env python3
import hashlib
import json
import subprocess
from pathlib import Path

root = Path.cwd()
fw = root / 'Momentum-Firmware'
trial = root / 'data/luna_dataset_1800/host_oracle_trial'
support = trial / 'infrared_support'
out = support / 'build' / 'infrared_probe'
source_root = fw / 'lib/infrared/encoder_decoder'
sources = sorted(source_root.rglob('*.c'))
cmd = [
    'clang', '-std=c11', '-O0', '-g',
    f'-I{support / "include"}', f'-I{trial / "include"}',
    f'-I{fw}', f'-I{fw / "furi"}', f'-I{fw / "lib"}',
    f'-I{fw / "lib/infrared/encoder_decoder"}',
    f'-I{fw / "lib/infrared/signal"}', f'-I{fw / "lib/infrared/worker"}',
    '-include', str(support / 'include/core/common_defines.h'),
    str(support / 'infrared_probe.c'), *map(str, sources), '-o', str(out),
]
compile_result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
(support / 'logs/compile.stdout').write_text(compile_result.stdout)
(support / 'logs/compile.stderr').write_text(compile_result.stderr)
if compile_result.returncode:
    print(compile_result.stderr)
    raise SystemExit(compile_result.returncode)
run_result = subprocess.run([str(out)], capture_output=True, text=True, timeout=10)
(support / 'logs/run.stdout').write_text(run_result.stdout)
(support / 'logs/run.stderr').write_text(run_result.stderr)
report = {
    'schema_version': 1,
    'scope': 'Compile and run actual pinned Momentum lib/infrared/encoder_decoder C sources against fixed independent NEC and SIRC timing fixtures; no codec routines mocked.',
    'platform': 'macOS host',
    'compiler': subprocess.run(['clang', '--version'], capture_output=True, text=True).stdout.splitlines()[0],
    'source_commit': 'd3f89dfe2ef6b01839201598e9be1590cba80322',
    'actual_source_paths': [p.relative_to(fw).as_posix() for p in sources],
    'actual_source_sha256': {p.relative_to(fw).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
    'support_shims': [
        'infrared_support/include/core/common_defines.h: COUNT_OF/MIN/MAX only',
        'host_oracle_trial/include/core/check.h: maps Furi assertions to host assert',
    ],
    'production_api_mocked': False,
    'fixture_oracle': 'fixed standard-format timing vectors constructed independently in infrared_probe.c; expected NEC/SIRC timings and decoded messages are asserted directly, with no encode-to-decode round trip used as the sole oracle',
    'compile_command': cmd,
    'compile_returncode': compile_result.returncode,
    'compile_stderr': compile_result.stderr,
    'run_returncode': run_result.returncode,
    'stdout': run_result.stdout,
    'stderr': run_result.stderr,
    'status': 'passed' if run_result.returncode == 0 else 'runtime_failed',
    'limitations': ['No firmware SDK build, hardware, capture, transmission, storage, or receiver integration was run.'],
}
(support / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'status': report['status'], 'compile_returncode': report['compile_returncode'], 'run_returncode': report['run_returncode'], 'stdout': report['stdout']}, indent=2))
if run_result.returncode:
    raise SystemExit(run_result.returncode)
