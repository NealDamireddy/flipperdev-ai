import json,hashlib,subprocess
from pathlib import Path
D=Path('data/luna_dataset_1800'); rows={}
for n in (87,89):
 for l in open(D/f'batches/batch_{n:03d}/train_candidates.jsonl'):
  r=json.loads(l);rows[r['seed']['candidate_id']]=r['seed']['exact_answer_files']['main.c']
out=D/'host_oracle_trial/b087_b089_protocol_models';out.mkdir(parents=True,exist_ok=True)
def sub(s,a,b): return s[s.index(a):s.index(b,s.index(a))]
def run(cid,src,harness):
 f=out/(cid+'.c'); exe=out/cid; f.write_text('#include <assert.h>\n#include <stdbool.h>\n#include <stddef.h>\n#include <stdint.h>\n'+src+'\n'+harness)
 sh=hashlib.sha256(f.read_bytes()).hexdigest();subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(f),'-o',str(exe)],check=True);r=subprocess.run([str(exe)],timeout=5,capture_output=True,text=True)
 if r.returncode: raise RuntimeError((cid,r.returncode,r.stderr))
 return {'candidate_id':cid,'exit_code':0,'source_sha256':sh,'binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'scope':'exact pure reducer/state functions extracted from answer C; no FuriThread/FuriMessageQueue/RTOS execution'}
results=[]
# Retry policy
s=rows['b087_train_worker_retry_budget']
p=sub(s,'enum { SUCCESS','typedef struct { uint32_t id; uint32_t attempt; } Request;')
p+=sub(s,'typedef struct { uint32_t id; uint32_t attempt; uint32_t kind; uint32_t value; } Reply;','typedef struct { FuriMessageQueue* requests;')
p+=sub(s,'typedef struct { uint32_t id; uint32_t next_attempt;','static int32_t worker')
h='''int main(void){RetryState s={.id=40U,.budget=1U,.value=99U};Reply stale={.id=40U,.attempt=1U,.kind=SUCCESS,.value=58U};if(apply_reply(&s,&stale)!=IGNORE||s.terminal||s.value!=99U)return 1;Reply tr={.id=40U,.kind=TRANSIENT};if(apply_reply(&s,&tr)!=RETRY)return 2;Reply ok={.id=40U,.attempt=1U,.kind=SUCCESS,.value=58U};if(apply_reply(&s,&ok)!=SUCCEEDED||s.value!=58U)return 3;RetryState p={.id=41U,.budget=2U};Reply bad={.id=41U,.kind=PERMANENT};if(apply_reply(&p,&bad)!=FAILED||p.next_attempt!=0U)return 4;return 0;}\n'''
results.append(run('b087_train_worker_retry_budget',p,h))
# Slot ownership state. Extract exact pure structures and transitions.
s=rows['b087_train_worker_buffer_slot_return']
p=sub(s,'enum { SLOTS=','typedef struct { FuriMessageQueue* pool;') if 'typedef struct { FuriMessageQueue* pool;' in s else ''
# source struct sequence has command/event/worker context; select needed types explicitly
p=sub(s,'typedef struct { bool busy; uint32_t generation; } SlotState;','typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; } Command;')
p+='\n'+sub(s,'typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; uint32_t sum; } Event;','typedef struct { Pool* pool;')
p+='\n'+sub(s,'static bool claim(','static bool accept_event')
p+='\n'+sub(s,'static bool accept_event(','static uint32_t sum_slot')
prefix='enum { SLOTS=2U, BYTES=4U, SLOT_RESULT=1U };\n'
h='''int main(void){SlotState s={0};if(!claim(&s,4U)||claim(&s,5U)||release_slot(&s,3U)||!s.busy||s.generation!=4U)return 1;if(!release_slot(&s,4U)||!claim(&s,5U))return 2;Pool pool={0};pool.state[0]=s;pool.state[0].generation=5U;pool.state[0].busy=true;uint32_t expected[2]={9U,0U};Event stale={.kind=SLOT_RESULT,.slot=0U,.generation=4U,.sum=9U};if(accept_event(&pool,&stale,expected)||!pool.state[0].busy)return 3;Event valid={.kind=SLOT_RESULT,.slot=0U,.generation=5U,.sum=9U};if(!accept_event(&pool,&valid,expected)||pool.state[0].busy)return 4;return 0;}\n'''
results.append(run('b087_train_worker_buffer_slot_return',prefix+p,h))
# Fan-in reducer
s=rows['b087_train_worker_job_fanin_poison_per_worker']
p='enum { WORKERS=2U, DONE=1U, STOPPED=2U };\n'+sub(s,'typedef struct { uint32_t kind; uint32_t worker_id; uint32_t job_id; uint32_t value; } Event;','typedef struct { uint32_t worker_id; FuriMessageQueue* in;')
p+=sub(s,'typedef struct { uint32_t job_mask;','static const uint32_t job_ids[WORKERS]')
p+=sub(s,'static const uint32_t job_ids[WORKERS]','static int32_t worker')
h='''int main(void){Summary s={0};Event b={.kind=DONE,.worker_id=1U,.job_id=10U,.value=24U},a={.kind=DONE,.worker_id=0U,.job_id=40U,.value=11U},sb={.kind=STOPPED,.worker_id=1U,.value=1U},sa={.kind=STOPPED,.worker_id=0U,.value=1U};if(!collect(&s,&b)||!collect(&s,&sb)||!collect(&s,&a)||!collect(&s,&sa))return 1;if(s.job_mask!=3U||s.stop_mask!=3U||s.values[0]!=11U||s.values[1]!=24U)return 2;if(collect(&s,&a))return 3;return 0;}\n'''
results.append(run('b087_train_worker_job_fanin_poison_per_worker',p,h))
# Drain/close ledger
s=rows['b089_train_worker_drain_close_accounting']
p='enum { JOBS=3U, TERMINAL=1U, CLOSE_ACK=2U, BAD_STATUS=-5 };\n'+sub(s,'typedef struct { uint32_t kind; uint32_t id; int32_t status; uint32_t value; uint32_t count; } Event;','typedef struct { FuriMessageQueue* in;')
p+=sub(s,'typedef struct { uint32_t mask;','static uint32_t slot_for(')
p+=sub(s,'static uint32_t slot_for(','static int32_t worker')
h='''int main(void){Summary s={0};Event a={.kind=TERMINAL,.id=29U,.status=BAD_STATUS},b={.kind=TERMINAL,.id=17U,.value=24U},c={.kind=TERMINAL,.id=41U,.value=15U},ack={.kind=CLOSE_ACK,.count=3U};if(!collect(&s,&a)||!collect(&s,&c)||!collect(&s,&b)||!collect(&s,&ack))return 1;if(s.mask!=7U||!s.closed||s.values[0]!=15U||s.values[1]!=24U||s.status[2]!=BAD_STATUS)return 2;if(collect(&s,&c))return 3;return 0;}\n'''
results.append(run('b089_train_worker_drain_close_accounting',p,h))
# Two-phase reducer
s=rows['b089_train_worker_prepare_abort_commit']
p='enum { PREPARED=1U, ABORTED=2U, COMMITTED=3U };\n'+sub(s,'typedef struct { uint32_t kind; uint32_t id; uint32_t proposal; uint32_t committed; } Event;','typedef struct { FuriMessageQueue* in;')
p+=sub(s,'typedef struct { uint32_t committed; uint32_t next_id;','static bool apply_event(')
p+=sub(s,'static bool apply_event(','static void emit')
h='''int main(void){Model m={.committed=20U,.next_id=1U};Event p1={.kind=PREPARED,.id=1U,.proposal=35U,.committed=20U},wrong={.kind=ABORTED,.id=2U,.proposal=35U,.committed=20U},a1={.kind=ABORTED,.id=1U,.proposal=35U,.committed=20U},p2={.kind=PREPARED,.id=2U,.proposal=48U,.committed=20U},c2={.kind=COMMITTED,.id=2U,.proposal=48U,.committed=48U};if(!apply_event(&m,&p1)||apply_event(&m,&wrong)||m.committed!=20U||!apply_event(&m,&a1)||m.committed!=20U)return 1;if(!apply_event(&m,&p2)||m.committed!=20U||!apply_event(&m,&c2)||m.committed!=48U)return 2;return 0;}\n'''
results.append(run('b089_train_worker_prepare_abort_commit',p,h))
report={'scope':'Exact pure protocol reducers extracted from candidate C; no Thread, MessageQueue, or RTOS execution simulated.','compiler':'cc -std=c11 -Wall -Wextra -Werror','runs':results}
f=out/'report.json';f.write_text(json.dumps(report,indent=2)+'\n');print('passed',len(results),'/5');print('report_sha256',hashlib.sha256(f.read_bytes()).hexdigest())
