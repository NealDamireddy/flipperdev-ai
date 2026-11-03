"""Trusted host oracle: compile real application logic and check its boundary cases."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--workspace', type=Path, required=True)
args = parser.parse_args()
# All generated artifacts remain outside the immutable application snapshot.
Path('oracle.c').write_text('''#include <stddef.h>
#include <assert.h>
size_t label_length(const char* text);
int main(void) {
 assert(label_length("") == 0);
 assert(label_length("a") == 1);
 assert(label_length("Flipper application SDK") == 23);
 return 0;
}
''')
build = subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', str(args.workspace / 'logic.c'), 'oracle.c', '-o', 'oracle'], capture_output=True, text=True)
run = subprocess.run([str(Path('oracle').resolve())], capture_output=True, text=True) if build.returncode == 0 else None
passed = run is not None and run.returncode == 0
print(json.dumps({'passed': passed, 'checks': [{'name': 'length_boundaries', 'passed': passed}], 'diagnostics': (build.stderr + (run.stderr if run else ''))[:4000]}))
