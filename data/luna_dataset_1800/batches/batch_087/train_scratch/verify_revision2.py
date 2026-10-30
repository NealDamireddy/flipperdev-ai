import hashlib
import json
import subprocess
from pathlib import Path

DATA = Path('data/luna_dataset_1800')
BATCH = DATA / 'batches/batch_087'
OUT = DATA / 'host_oracle_trial/b087_revision2_models'
OUT.mkdir(parents=True, exist_ok=True)
rows = {}
for path in [BATCH / 'train_candidates_revision2.jsonl', DATA / 'batches/batch_089/train_candidates.jsonl']:
    for line in path.read_text().splitlines():
        row = json.loads(line)
        rows[row['seed']['candidate_id']] = row['seed']['exact_answer_files']['main.c']

def sub(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]

def run(candidate_id, source, harness):
    cfile = OUT / f'{candidate_id}.c'
    executable = OUT / candidate_id
    cfile.write_text('#include <assert.h>\n#include <stdbool.h>\n#include <stddef.h>\n#include <stdint.h>\n#define furi_check(x) assert(x)\n' + source + '\n' + harness)
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', str(cfile), '-o', str(executable)], check=True)
    result = subprocess.run([str(executable)], timeout=5, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError((candidate_id, result.returncode, result.stderr))
    return {'candidate_id': candidate_id, 'exit_code': 0,
            'source_sha256': hashlib.sha256(cfile.read_bytes()).hexdigest(),
            'binary_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(),
            'scope': 'exact pure reducer/state functions from candidate C; no RTOS execution'}

results = []
s = rows['b087_train_worker_retry_budget']
p = sub(s, 'enum { WORKER_REPLY_SUCCESS', 'typedef struct { uint32_t id; uint32_t attempt; } Request;')
p += sub(s, 'typedef struct { uint32_t id; uint32_t attempt; uint32_t kind; uint32_t value; } Reply;', 'typedef struct { FuriMessageQueue* requests;')
p += sub(s, 'typedef struct { uint32_t id; uint32_t next_attempt;', 'static int32_t worker')
h = '''int main(void) { RetryState s={.id=40U,.next_attempt=0U,.budget=1U,.value=99U}; Reply stale={.id=40U,.attempt=1U,.kind=WORKER_REPLY_SUCCESS,.value=58U}; if(apply_reply(&s,&stale)!=IGNORE||s.terminal||s.value!=99U)return 1; Reply temp={.id=40U,.attempt=0U,.kind=TRANSIENT}; if(apply_reply(&s,&temp)!=RETRY)return 2; Reply ok={.id=40U,.attempt=1U,.kind=WORKER_REPLY_SUCCESS,.value=58U}; if(apply_reply(&s,&ok)!=SUCCEEDED||s.value!=58U)return 3; RetryState p={.id=41U,.budget=2U}; Reply denied={.id=41U,.kind=PERMANENT}; if(apply_reply(&p,&denied)!=FAILED||p.next_attempt!=0U)return 4; return 0; }\n'''
results.append(run('b087_train_worker_retry_budget', p, h))
# Slot row preserved as-is; pure state routines are independently regression-checked.
s = rows['b087_train_worker_buffer_slot_return']
p = sub(s, 'enum { SLOTS=', 'typedef struct { FuriMessageQueue* pool;') if 'typedef struct { FuriMessageQueue* pool;' in s else ''
p = 'enum { SLOTS=2U, BYTES=4U, SLOT_RESULT=1U };\n' + sub(s, 'typedef struct { bool busy; uint32_t generation; } SlotState;', 'typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; } Command;')
p += '\n' + sub(s, 'typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; uint32_t sum; } Event;', 'typedef struct { Pool* pool;')
p += '\n' + sub(s, 'static bool claim(', 'static uint32_t sum_slot')
p += '\n' + sub(s, 'static bool accept_event(', 'static uint32_t sum_slot') if False else ''
# Correct bounded extraction for both state functions.
fn_start = s.index('static bool claim(')
worker = s.index('static int32_t worker', fn_start)
p = 'enum { SLOTS=2U, BYTES=4U, SLOT_RESULT=1U };\n'
p += sub(s, 'typedef struct { bool busy; uint32_t generation; } SlotState;', 'typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; } Command;')
p += '\n' + sub(s, 'typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; uint32_t sum; } Event;', 'typedef struct { Pool* pool;')
p += '\n' + s[fn_start:s.index('static uint32_t sum_slot', fn_start)]
h = '''int main(void) { SlotState s={0}; if(!claim(&s,4U)||claim(&s,5U)||release_slot(&s,3U)||!s.busy||s.generation!=4U)return 1; if(!release_slot(&s,4U)||!claim(&s,5U))return 2; Pool pool={0}; pool.state[0]=s; uint32_t expected[2]={9U,0U}; Event stale={.kind=SLOT_RESULT,.slot=0U,.generation=4U,.sum=9U}; if(accept_event(&pool,&stale,expected)||!pool.state[0].busy)return 3; Event valid={.kind=SLOT_RESULT,.slot=0U,.generation=5U,.sum=9U}; if(!accept_event(&pool,&valid,expected)||pool.state[0].busy)return 4; return 0; }\n'''
results.append(run('b087_train_worker_buffer_slot_return', p, h))
s = rows['b087_train_worker_job_fanin_poison_per_worker']
p = 'enum { WORKERS=2U, DONE=1U, STOPPED=2U };\n'
p += sub(s, 'typedef struct { uint32_t kind; uint32_t worker_id; uint32_t job_id; uint32_t value; } Event;', 'typedef struct { uint32_t worker_id; FuriMessageQueue* in;')
p += sub(s, 'typedef struct { uint32_t job_mask;', 'static int32_t worker')
h = '''int main(void) { Summary s={0}; Event b={.kind=DONE,.worker_id=1U,.job_id=10U,.value=24U},a={.kind=DONE,.worker_id=0U,.job_id=40U,.value=11U},sb={.kind=STOPPED,.worker_id=1U,.value=1U},sa={.kind=STOPPED,.worker_id=0U,.value=1U}; if(!collect(&s,&b)||!collect(&s,&sb)||!collect(&s,&a)||!collect(&s,&sa))return 1; if(s.job_mask!=3U||s.stop_mask!=3U||s.values[0]!=11U||s.values[1]!=24U)return 2; if(collect(&s,&a))return 3; return 0; }\n'''
results.append(run('b087_train_worker_job_fanin_poison_per_worker', p, h))
report = {'scope': 'Exact pure protocol reducers extracted from candidate C; no Thread, MessageQueue, or RTOS execution simulated.', 'compiler': 'cc -std=c11 -Wall -Wextra -Werror', 'runs': results}
f = OUT / 'report.json'
f.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'passed': len(results), 'report': str(f), 'report_sha256': hashlib.sha256(f.read_bytes()).hexdigest(), 'runs': results}, indent=2))
