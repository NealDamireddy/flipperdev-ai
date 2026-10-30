import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
D=Path('data/luna_dataset_1800'); p=json.load(open(D/'progress.json')); rows=[json.loads(x) for x in open(D/p['export']/'train.jsonl')]
t=next(x for x in rows if x['candidate_id']=='b038_train_worker_atomic_validate'); q=next(x for x in rows if x['candidate_id']=='b002_train_mq_02')
paths=sorted(set(t['source_paths'])|set(q['source_paths'])); blobs={**t['git_blob_shas'],**q['git_blob_shas']}; shas={**t['sha256_hashes'],**q['sha256_hashes']}
base={'bucket':'B','task_category':'furi_hal_api_usage','task_family':'train_thread_worker_lifecycle','origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':'d3f89dfe2ef6b01839201598e9be1590cba80322','git_blob_shas':blobs,'sha256_hashes':shas,'license':'GPL-3.0','pin_version':'1'}

APPS87=[
{'id':'b087_train_worker_retry_budget','scenario':'fixed retry budget distinguishes deterministic transient and permanent replies','prompt':'Create a complete external app with one finite worker and one-slot request/reply queues. Request 40 attempt 0 returns a deterministic transient error and attempt 1 succeeds with value 58. Give it a one-retry budget; commit only on success. Request 41 has retry budget two but attempt 0 returns a permanent error, so do not retry it. Correlate every reply by request ID and attempt. Include pure reducer checks for stale attempts, transient retry, success, and permanent failure. Use app-thread request/response handshakes, configure while stopped, keep queues/context through join, and avoid timing or timeout assumptions.', 'explanation':'A fixed worker fixture drives a bounded retry state machine: retry exactly one transient result, accept the correlated success, and terminate on permanent failure regardless of remaining budget. Each message exchange completes before the next request, so the one-slot queues do not depend on scheduling.', 'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>
enum { REQUESTS = 3U, WORKER_DONE = 3 };
enum { SUCCESS = 0U, TRANSIENT = 1U, PERMANENT = 2U };
enum { IGNORE = 0U, RETRY = 1U, SUCCEEDED = 2U, FAILED = 3U };
typedef struct { uint32_t id; uint32_t attempt; } Request;
typedef struct { uint32_t id; uint32_t attempt; uint32_t kind; uint32_t value; } Reply;
typedef struct { FuriMessageQueue* requests; FuriMessageQueue* replies; } WorkerContext;
typedef struct { uint32_t id; uint32_t next_attempt; uint32_t budget; uint32_t value; bool terminal; bool succeeded; } RetryState;
static uint32_t apply_reply(RetryState* state,const Reply* reply) {
    if(state==NULL || reply==NULL || state->terminal) { return IGNORE; }
    if(reply->id!=state->id || reply->attempt!=state->next_attempt) { return IGNORE; }
    if(reply->kind==SUCCESS) { state->value=reply->value; state->terminal=true; state->succeeded=true; return SUCCEEDED; }
    if(reply->kind==TRANSIENT) {
        if(state->next_attempt<state->budget) { state->next_attempt++; return RETRY; }
        state->terminal=true; return FAILED;
    }
    if(reply->kind==PERMANENT) { state->terminal=true; return FAILED; }
    return IGNORE;
}
static int32_t worker(void* context) {
    WorkerContext* w=context; furi_check(w!=NULL);
    for(uint32_t i=0U;i<REQUESTS;i++) {
        Request r={0}; furi_check(furi_message_queue_get(w->requests,&r,FuriWaitForever)==FuriStatusOk);
        Reply out={.id=r.id,.attempt=r.attempt,.kind=PERMANENT,.value=0U};
        if(r.id==40U && r.attempt==0U) { out.kind=TRANSIENT; }
        else if(r.id==40U && r.attempt==1U) { out.kind=SUCCESS; out.value=58U; }
        furi_check(furi_message_queue_put(w->replies,&out,0U)==FuriStatusOk);
    }
    return WORKER_DONE;
}
static Reply exchange(FuriMessageQueue* requests,FuriMessageQueue* replies,uint32_t id,uint32_t attempt) {
    Request r={.id=id,.attempt=attempt}; furi_check(furi_message_queue_put(requests,&r,0U)==FuriStatusOk);
    Reply reply={0}; furi_check(furi_message_queue_get(replies,&reply,FuriWaitForever)==FuriStatusOk); return reply;
}
static void check_model(void) {
    RetryState s={.id=40U,.next_attempt=0U,.budget=1U,.value=99U};
    Reply stale={.id=40U,.attempt=1U,.kind=SUCCESS,.value=58U};
    furi_check(apply_reply(&s,&stale)==IGNORE && !s.terminal && s.value==99U);
    Reply temp={.id=40U,.attempt=0U,.kind=TRANSIENT}; furi_check(apply_reply(&s,&temp)==RETRY);
    Reply ok={.id=40U,.attempt=1U,.kind=SUCCESS,.value=58U}; furi_check(apply_reply(&s,&ok)==SUCCEEDED && s.value==58U);
    RetryState p={.id=41U,.budget=2U}; Reply denied={.id=41U,.kind=PERMANENT};
    furi_check(apply_reply(&p,&denied)==FAILED && p.next_attempt==0U && !p.succeeded);
}
int32_t b087_train_worker_retry_budget_app(void* context) {
    UNUSED(context); check_model();
    FuriMessageQueue* in=furi_message_queue_alloc(1U,sizeof(Request)); FuriMessageQueue* out=furi_message_queue_alloc(1U,sizeof(Reply));
    WorkerContext wc={.requests=in,.replies=out}; FuriThread* th=furi_thread_alloc();
    furi_thread_set_name(th,"retry-budget"); furi_thread_set_stack_size(th,2048U); furi_thread_set_callback(th,worker); furi_thread_set_context(th,&wc); furi_thread_start(th);
    RetryState a={.id=40U,.budget=1U}; Reply r=exchange(in,out,40U,0U); furi_check(apply_reply(&a,&r)==RETRY);
    r=exchange(in,out,40U,a.next_attempt); furi_check(apply_reply(&a,&r)==SUCCEEDED);
    RetryState b={.id=41U,.budget=2U}; r=exchange(in,out,41U,0U); furi_check(apply_reply(&b,&r)==FAILED);
    furi_check(a.value==58U && b.terminal && !b.succeeded);
    furi_check(furi_thread_join(th)); furi_check(furi_thread_get_state(th)==FuriThreadStateStopped); furi_check(furi_thread_get_return_code(th)==WORKER_DONE);
    furi_check(furi_message_queue_get_count(in)==0U && furi_message_queue_get_count(out)==0U);
    furi_thread_free(th); furi_message_queue_free(out); furi_message_queue_free(in); return 0;
}
'''},
{'id':'b087_train_worker_buffer_slot_return','scenario':'slot-ID and generation ownership transfer with reuse only after matching return','prompt':'Create a complete external app with an app-owned two-slot byte buffer pool and one finite worker. Submit slots 0 and 1 with generation 1 via a bounded request queue; the worker reads the named slot and returns its ID, generation, and checksum. The app collects by slot ID, rejects duplicate submission and stale-generation return, and releases each slot only after a matching return. Then modify/reuse slot 0 at generation 2, verify its new checksum, send STOP, receive STOP_ACK, join, and tear down. Include pure ownership-state checks for claim, duplicate claim, stale return, valid return, and reuse. Keep pool/context/queues alive until join; no mutex, timeout, RTOS mock, or device claim.', 'explanation':'The app-owned bytes remain stable while their slot is in flight; the worker reads but never frees or mutates them. Slot ID plus generation prevents a stale completion from releasing a newer lease. The app only writes the returned slot and joins before destroying queues or pool context.', 'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>
enum { SLOTS=2U, BYTES=4U, WORKER_DONE=3 };
enum { DO_SLOT=1U, STOP=2U, SLOT_RESULT=1U, STOP_ACK=2U };
typedef struct { bool busy; uint32_t generation; } SlotState;
typedef struct { uint8_t bytes[SLOTS][BYTES]; uint32_t length[SLOTS]; SlotState state[SLOTS]; } Pool;
typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; } Command;
typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; uint32_t sum; } Event;
typedef struct { Pool* pool; FuriMessageQueue* in; FuriMessageQueue* out; } WorkerContext;
static bool claim(SlotState* s,uint32_t generation) {
    if(s==NULL || s->busy || generation==0U || generation<=s->generation) { return false; }
    s->busy=true; s->generation=generation; return true;
}
static bool release_slot(SlotState* s,uint32_t generation) {
    if(s==NULL || !s->busy || s->generation!=generation) { return false; }
    s->busy=false; return true;
}
static bool accept_event(Pool* pool,const Event* event,const uint32_t expected[SLOTS]) {
    if(pool==NULL || event==NULL || expected==NULL || event->kind!=SLOT_RESULT || event->slot>=SLOTS) { return false; }
    if(!pool->state[event->slot].busy || pool->state[event->slot].generation!=event->generation) { return false; }
    if(event->sum!=expected[event->slot]) { return false; }
    return release_slot(&pool->state[event->slot],event->generation);
}
static uint32_t sum_slot(const Pool* pool,uint32_t slot) {
    furi_check(pool!=NULL && slot<SLOTS && pool->length[slot]<=BYTES); uint32_t sum=0U;
    for(uint32_t i=0U;i<pool->length[slot];i++) { sum+=pool->bytes[slot][i]; }
    return sum;
}
static int32_t worker(void* context) {
    WorkerContext* w=context; furi_check(w!=NULL && w->pool!=NULL); uint32_t count=0U;
    for(;;) {
        Command c={0}; furi_check(furi_message_queue_get(w->in,&c,FuriWaitForever)==FuriStatusOk);
        if(c.kind==STOP) {
            Event ack={.kind=STOP_ACK,.sum=count}; furi_check(furi_message_queue_put(w->out,&ack,FuriWaitForever)==FuriStatusOk); return (int32_t)count;
        }
        furi_check(c.kind==DO_SLOT && c.slot<SLOTS);
        Event e={.kind=SLOT_RESULT,.slot=c.slot,.generation=c.generation,.sum=sum_slot(w->pool,c.slot)};
        furi_check(furi_message_queue_put(w->out,&e,FuriWaitForever)==FuriStatusOk); count++;
    }
}
static void submit(FuriMessageQueue* q,Pool* pool,uint32_t slot,uint32_t generation) {
    furi_check(claim(&pool->state[slot],generation)); Command c={.kind=DO_SLOT,.slot=slot,.generation=generation};
    furi_check(furi_message_queue_put(q,&c,0U)==FuriStatusOk);
}
static void check_model(void) {
    SlotState s={0}; furi_check(claim(&s,4U)); furi_check(!claim(&s,5U)); furi_check(!release_slot(&s,3U));
    furi_check(s.busy && s.generation==4U); furi_check(release_slot(&s,4U)); furi_check(claim(&s,5U));
}
int32_t b087_train_worker_buffer_slot_return_app(void* context) {
    UNUSED(context); check_model();
    Pool pool={.bytes={{1U,2U,3U,0U},{4U,5U,6U,0U}},.length={3U,3U},.state={{false,0U},{false,0U}}};
    uint32_t expected[SLOTS]={6U,15U}; FuriMessageQueue* in=furi_message_queue_alloc(2U,sizeof(Command)); FuriMessageQueue* out=furi_message_queue_alloc(2U,sizeof(Event));
    WorkerContext wc={.pool=&pool,.in=in,.out=out}; submit(in,&pool,0U,1U); submit(in,&pool,1U,1U); furi_check(!claim(&pool.state[0],2U));
    FuriThread* th=furi_thread_alloc(); furi_thread_set_name(th,"slot-return"); furi_thread_set_stack_size(th,2048U); furi_thread_set_callback(th,worker); furi_thread_set_context(th,&wc); furi_thread_start(th);
    for(uint32_t i=0U;i<SLOTS;i++) { Event e={0}; furi_check(furi_message_queue_get(out,&e,FuriWaitForever)==FuriStatusOk); furi_check(accept_event(&pool,&e,expected)); }
    furi_check(!pool.state[0].busy && !pool.state[1].busy);
    pool.bytes[0][0]=10U; pool.bytes[0][1]=20U; pool.length[0]=2U; expected[0]=30U; submit(in,&pool,0U,2U);
    Event reused={0}; furi_check(furi_message_queue_get(out,&reused,FuriWaitForever)==FuriStatusOk); furi_check(accept_event(&pool,&reused,expected));
    Command stop={.kind=STOP}; furi_check(furi_message_queue_put(in,&stop,0U)==FuriStatusOk); Event ack={0}; furi_check(furi_message_queue_get(out,&ack,FuriWaitForever)==FuriStatusOk);
    furi_check(ack.kind==STOP_ACK && ack.sum==WORKER_DONE); furi_check(furi_thread_join(th)); furi_check(furi_thread_get_state(th)==FuriThreadStateStopped); furi_check(furi_thread_get_return_code(th)==WORKER_DONE);
    furi_check(furi_message_queue_get_count(in)==0U && furi_message_queue_get_count(out)==0U);
    furi_thread_free(th); furi_message_queue_free(out); furi_message_queue_free(in); return 0;
}
'''},
{'id':'b087_train_worker_job_fanin_poison_per_worker','scenario':'two-worker fanout keyed fan-in and one explicit stop marker per worker','prompt':'Create a complete external app with two finite workers, each on its own two-slot command queue containing one fixed job and one STOP marker. Both publish tagged results and STOP_ACK events to a bounded shared output queue. Collect both results by job ID and both acknowledgments by worker ID without assuming arrival order; verify job 40 sums to 11 and job 10 multiplies to 24. Include a pure reducer check feeding events in reverse order and rejecting a duplicate result. Join both stopped workers before freeing their contexts and queues. Configure callbacks/contexts before start; no timing assumptions or synchronization APIs besides Thread and MessageQueue.', 'explanation':'Separate per-worker queues guarantee that each worker consumes exactly one stop marker. A shared output queue performs fan-in, and the reducer maps completion by job and worker identity rather than thread scheduling order. This extends independent worker jobs into a bounded job-dispatch protocol without assuming which worker reports first.', 'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>
enum { WORKERS=2U, INPUTS=2U, OUTPUTS=4U };
enum { JOB=1U, STOP=2U, DONE=1U, STOPPED=2U, ADD=1U, MUL=2U };
typedef struct { uint32_t kind; uint32_t job_id; uint32_t op; uint32_t left; uint32_t right; } Command;
typedef struct { uint32_t kind; uint32_t worker_id; uint32_t job_id; uint32_t value; } Event;
typedef struct { uint32_t worker_id; FuriMessageQueue* in; FuriMessageQueue* out; } WorkerContext;
typedef struct { uint32_t job_mask; uint32_t stop_mask; uint32_t values[WORKERS]; } Summary;
static const uint32_t job_ids[WORKERS]={40U,10U};
static bool collect(Summary* s,const Event* e) {
    if(s==NULL || e==NULL || e->worker_id>=WORKERS) { return false; }
    if(e->kind==DONE) {
        uint32_t slot=WORKERS; for(uint32_t i=0U;i<WORKERS;i++) { if(job_ids[i]==e->job_id) { slot=i; break; } }
        if(slot>=WORKERS || slot!=e->worker_id || (s->job_mask&(1U<<slot))!=0U) { return false; }
        s->values[slot]=e->value; s->job_mask|=1U<<slot; return true;
    }
    if(e->kind==STOPPED) {
        uint32_t bit=1U<<e->worker_id; if((s->stop_mask&bit)!=0U || e->job_id!=0U || e->value!=1U) { return false; }
        s->stop_mask|=bit; return true;
    }
    return false;
}
static int32_t worker(void* context) {
    WorkerContext* w=context; furi_check(w!=NULL); uint32_t done=0U;
    for(uint32_t i=0U;i<INPUTS;i++) {
        Command c={0}; furi_check(furi_message_queue_get(w->in,&c,FuriWaitForever)==FuriStatusOk);
        if(c.kind==STOP) {
            furi_check(done==1U); Event e={.kind=STOPPED,.worker_id=w->worker_id,.value=done};
            furi_check(furi_message_queue_put(w->out,&e,0U)==FuriStatusOk); return (int32_t)done;
        }
        furi_check(c.kind==JOB); uint32_t value=0U;
        if(c.op==ADD) { value=c.left+c.right; } else { furi_check(c.op==MUL); value=c.left*c.right; }
        Event e={.kind=DONE,.worker_id=w->worker_id,.job_id=c.job_id,.value=value};
        furi_check(furi_message_queue_put(w->out,&e,0U)==FuriStatusOk); done++;
    }
    return -1;
}
static void check_model(void) {
    Summary s={0}; Event b={.kind=DONE,.worker_id=1U,.job_id=10U,.value=24U}; Event a={.kind=DONE,.worker_id=0U,.job_id=40U,.value=11U};
    Event sb={.kind=STOPPED,.worker_id=1U,.value=1U}; Event sa={.kind=STOPPED,.worker_id=0U,.value=1U};
    furi_check(collect(&s,&b) && collect(&s,&sb) && collect(&s,&a) && collect(&s,&sa));
    furi_check(s.job_mask==3U && s.stop_mask==3U && s.values[0]==11U && s.values[1]==24U); furi_check(!collect(&s,&a));
}
int32_t b087_train_worker_job_fanin_poison_per_worker_app(void* context) {
    UNUSED(context); check_model(); FuriMessageQueue* in[WORKERS]={furi_message_queue_alloc(INPUTS,sizeof(Command)),furi_message_queue_alloc(INPUTS,sizeof(Command))};
    FuriMessageQueue* out=furi_message_queue_alloc(OUTPUTS,sizeof(Event));
    Command a[INPUTS]={{.kind=JOB,.job_id=40U,.op=ADD,.left=3U,.right=8U},{.kind=STOP}};
    Command b[INPUTS]={{.kind=JOB,.job_id=10U,.op=MUL,.left=4U,.right=6U},{.kind=STOP}};
    for(uint32_t i=0U;i<INPUTS;i++) { furi_check(furi_message_queue_put(in[0],&a[i],0U)==FuriStatusOk); furi_check(furi_message_queue_put(in[1],&b[i],0U)==FuriStatusOk); }
    WorkerContext contexts[WORKERS]={{.worker_id=0U,.in=in[0],.out=out},{.worker_id=1U,.in=in[1],.out=out}};
    FuriThread* th[WORKERS]={furi_thread_alloc(),furi_thread_alloc()};
    for(uint32_t i=0U;i<WORKERS;i++) { furi_thread_set_name(th[i],i==0U?"fanout-a":"fanout-b"); furi_thread_set_stack_size(th[i],2048U); furi_thread_set_callback(th[i],worker); furi_thread_set_context(th[i],&contexts[i]); }
    for(uint32_t i=0U;i<WORKERS;i++) { furi_thread_start(th[i]); }
    Summary s={0}; for(uint32_t i=0U;i<OUTPUTS;i++) { Event e={0}; furi_check(furi_message_queue_get(out,&e,FuriWaitForever)==FuriStatusOk); furi_check(collect(&s,&e)); }
    furi_check(s.job_mask==3U && s.stop_mask==3U && s.values[0]==11U && s.values[1]==24U);
    for(uint32_t i=0U;i<WORKERS;i++) { furi_check(furi_thread_join(th[i])); furi_check(furi_thread_get_state(th[i])==FuriThreadStateStopped); furi_check(furi_thread_get_return_code(th[i])==1); furi_thread_free(th[i]); furi_message_queue_free(in[i]); }
    furi_check(furi_message_queue_get_count(out)==0U); furi_message_queue_free(out); return 0;
}
'''},
]

APPS89=[
{'id':'b089_train_worker_drain_close_accounting','scenario':'accepted jobs receive terminal results before queue close acknowledgment','prompt':'Create a complete external app that queues three finite jobs with distinct IDs followed by a CLOSE marker. The worker emits exactly one terminal success or error record per accepted job, processes CLOSE only after all three, emits CLOSE_ACK with processed count, and returns. The app accounts for jobs by stable ID without assuming result order; the fixed jobs yield ID 41 value 15, ID 17 value 24, and ID 29 an unsupported-operation error. Include an out-of-order reducer check and duplicate rejection. Join and verify all terminal records plus close acknowledgment before freeing the drained queues and stopped worker. No timing or forced-stop claims.', 'explanation':'The close marker is ordered after accepted work, but application completion is based on terminal accounting for all three IDs plus the acknowledgment, not an empty queue or elapsed time. Unsupported work still receives one terminal error. The worker returns only after consuming CLOSE, and resources are released after join and drain.', 'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>
enum { JOBS=3U, COMMANDS=4U, RESULTS=4U, WORKER_DONE=3 };
enum { DO_JOB=1U, CLOSE=2U, TERMINAL=1U, CLOSE_ACK=2U, ADD=1U, MUL=2U, BAD_OP=99U, BAD_STATUS=-5 };
typedef struct { uint32_t kind; uint32_t id; uint32_t op; uint32_t left; uint32_t right; } Command;
typedef struct { uint32_t kind; uint32_t id; int32_t status; uint32_t value; uint32_t count; } Event;
typedef struct { FuriMessageQueue* in; FuriMessageQueue* out; } WorkerContext;
typedef struct { uint32_t mask; bool closed; int32_t status[JOBS]; uint32_t values[JOBS]; } Summary;
static uint32_t slot_for(uint32_t id) {
    if(id==41U) { return 0U; } if(id==17U) { return 1U; } if(id==29U) { return 2U; } return JOBS;
}
static bool collect(Summary* s,const Event* e) {
    if(s==NULL || e==NULL) { return false; }
    if(e->kind==CLOSE_ACK) { if(s->closed || e->count!=JOBS) { return false; } s->closed=true; return true; }
    if(e->kind!=TERMINAL) { return false; }
    uint32_t slot=slot_for(e->id); if(slot>=JOBS || (s->mask&(1U<<slot))!=0U) { return false; }
    s->status[slot]=e->status; s->values[slot]=e->value; s->mask|=1U<<slot; return true;
}
static int32_t worker(void* context) {
    WorkerContext* w=context; furi_check(w!=NULL); uint32_t processed=0U;
    for(;;) {
        Command c={0}; furi_check(furi_message_queue_get(w->in,&c,FuriWaitForever)==FuriStatusOk);
        if(c.kind==CLOSE) { furi_check(processed==JOBS); Event ack={.kind=CLOSE_ACK,.count=processed}; furi_check(furi_message_queue_put(w->out,&ack,0U)==FuriStatusOk); return (int32_t)processed; }
        furi_check(c.kind==DO_JOB); Event e={.kind=TERMINAL,.id=c.id,.status=0,.value=0U};
        if(c.op==ADD) { e.value=c.left+c.right; } else if(c.op==MUL) { e.value=c.left*c.right; } else { e.status=BAD_STATUS; }
        furi_check(furi_message_queue_put(w->out,&e,0U)==FuriStatusOk); processed++;
    }
}
static void check_model(void) {
    Summary s={0}; Event e2={.kind=TERMINAL,.id=29U,.status=BAD_STATUS}; Event e1={.kind=TERMINAL,.id=17U,.value=24U}; Event e0={.kind=TERMINAL,.id=41U,.value=15U}; Event ack={.kind=CLOSE_ACK,.count=JOBS};
    furi_check(collect(&s,&e2) && collect(&s,&e0) && collect(&s,&e1) && collect(&s,&ack));
    furi_check(s.mask==7U && s.closed && s.values[0]==15U && s.values[1]==24U && s.status[2]==BAD_STATUS); furi_check(!collect(&s,&e0));
}
int32_t b089_train_worker_drain_close_accounting_app(void* context) {
    UNUSED(context); check_model(); FuriMessageQueue* in=furi_message_queue_alloc(COMMANDS,sizeof(Command)); FuriMessageQueue* out=furi_message_queue_alloc(RESULTS,sizeof(Event));
    Command input[COMMANDS]={{.kind=DO_JOB,.id=41U,.op=ADD,.left=7U,.right=8U},{.kind=DO_JOB,.id=17U,.op=MUL,.left=4U,.right=6U},{.kind=DO_JOB,.id=29U,.op=BAD_OP,.left=3U,.right=2U},{.kind=CLOSE}};
    for(uint32_t i=0U;i<COMMANDS;i++) { furi_check(furi_message_queue_put(in,&input[i],0U)==FuriStatusOk); }
    WorkerContext wc={.in=in,.out=out}; FuriThread* th=furi_thread_alloc(); furi_thread_set_name(th,"drain-close"); furi_thread_set_stack_size(th,2048U); furi_thread_set_callback(th,worker); furi_thread_set_context(th,&wc); furi_thread_start(th);
    Summary s={0}; while(s.mask!=7U || !s.closed) { Event e={0}; furi_check(furi_message_queue_get(out,&e,FuriWaitForever)==FuriStatusOk); furi_check(collect(&s,&e)); }
    furi_check(furi_thread_join(th)); furi_check(furi_thread_get_state(th)==FuriThreadStateStopped); furi_check(furi_thread_get_return_code(th)==WORKER_DONE);
    furi_check(s.status[0]==0 && s.values[0]==15U && s.status[1]==0 && s.values[1]==24U && s.status[2]==BAD_STATUS);
    furi_check(furi_message_queue_get_count(in)==0U && furi_message_queue_get_count(out)==0U);
    furi_thread_free(th); furi_message_queue_free(out); furi_message_queue_free(in); return 0;
}
'''},
{'id':'b089_train_worker_prepare_abort_commit','scenario':'prepare/abort preserves committed state before a later explicit commit','prompt':'Create a complete external app implementing a finite two-phase worker protocol with one-slot command/event queues. The worker owns committed value 20. For transaction 1, validate proposal 35 and emit PREPARED without modifying committed state; honor the app’s ABORT and emit ABORTED with committed value still 20. For transaction 2, prepare proposal 48 and wait for the matching COMMIT; only then update state and emit COMMITTED with value 48. The app must process each acknowledgment before its next decision and publish 48 only after commit. Include pure reducer checks for prepare/abort/prepare/commit and mismatched transaction rejection. Join before reading final worker state or freeing context/queues; no timing claims or other synchronization APIs.', 'explanation':'A valid proposal is staged separately from committed state. The first transaction proves abort preserves the prior value; the second proves only a matching explicit commit changes the value. Request/event handshakes make this protocol deterministic without timeouts, and the worker returns after its fixed two transactions.', 'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>
enum { TRANSACTIONS=2U, WORKER_DONE=2 };
enum { PREPARE=1U, ABORT=2U, COMMIT=3U, PREPARED=1U, ABORTED=2U, COMMITTED=3U };
typedef struct { uint32_t kind; uint32_t id; uint32_t value; } Command;
typedef struct { uint32_t kind; uint32_t id; uint32_t proposal; uint32_t committed; } Event;
typedef struct { FuriMessageQueue* in; FuriMessageQueue* out; uint32_t committed; } WorkerContext;
typedef struct { uint32_t committed; uint32_t next_id; uint32_t pending_id; uint32_t pending_value; bool pending; } Model;
static bool apply_event(Model* m,const Event* e) {
    if(m==NULL || e==NULL) { return false; }
    if(e->kind==PREPARED) {
        if(m->pending || e->id!=m->next_id || e->committed!=m->committed || e->proposal<10U || e->proposal>100U) { return false; }
        m->pending=true; m->pending_id=e->id; m->pending_value=e->proposal; return true;
    }
    if(!m->pending || e->id!=m->pending_id) { return false; }
    if(e->kind==ABORTED) {
        if(e->committed!=m->committed || e->proposal!=m->pending_value) { return false; }
        m->pending=false; m->next_id++; return true;
    }
    if(e->kind==COMMITTED) {
        if(e->proposal!=m->pending_value || e->committed!=m->pending_value) { return false; }
        m->committed=e->committed; m->pending=false; m->next_id++; return true;
    }
    return false;
}
static void emit(WorkerContext* w,Event e) { furi_check(furi_message_queue_put(w->out,&e,FuriWaitForever)==FuriStatusOk); }
static int32_t worker(void* context) {
    WorkerContext* w=context; furi_check(w!=NULL);
    for(uint32_t i=0U;i<TRANSACTIONS;i++) {
        Command p={0}; furi_check(furi_message_queue_get(w->in,&p,FuriWaitForever)==FuriStatusOk);
        furi_check(p.kind==PREPARE && p.id==i+1U && p.value>=10U && p.value<=100U);
        Event ready={.kind=PREPARED,.id=p.id,.proposal=p.value,.committed=w->committed}; emit(w,ready);
        Command d={0}; furi_check(furi_message_queue_get(w->in,&d,FuriWaitForever)==FuriStatusOk); furi_check(d.id==p.id);
        if(d.kind==ABORT) { Event e={.kind=ABORTED,.id=d.id,.proposal=p.value,.committed=w->committed}; emit(w,e); }
        else { furi_check(d.kind==COMMIT); w->committed=p.value; Event e={.kind=COMMITTED,.id=d.id,.proposal=p.value,.committed=w->committed}; emit(w,e); }
    }
    return WORKER_DONE;
}
static Event receive(FuriMessageQueue* q) { Event e={0}; furi_check(furi_message_queue_get(q,&e,FuriWaitForever)==FuriStatusOk); return e; }
static void send(FuriMessageQueue* q,uint32_t kind,uint32_t id,uint32_t value) { Command c={.kind=kind,.id=id,.value=value}; furi_check(furi_message_queue_put(q,&c,0U)==FuriStatusOk); }
static void check_model(void) {
    Model m={.committed=20U,.next_id=1U}; Event p1={.kind=PREPARED,.id=1U,.proposal=35U,.committed=20U}; Event wrong={.kind=ABORTED,.id=2U,.committed=20U}; Event a1={.kind=ABORTED,.id=1U,.proposal=35U,.committed=20U}; Event p2={.kind=PREPARED,.id=2U,.proposal=48U,.committed=20U}; Event c2={.kind=COMMITTED,.id=2U,.proposal=48U,.committed=48U};
    furi_check(apply_event(&m,&p1)); furi_check(!apply_event(&m,&wrong)); furi_check(m.committed==20U && m.pending); furi_check(apply_event(&m,&a1));
    furi_check(m.committed==20U && !m.pending); furi_check(apply_event(&m,&p2)); furi_check(m.committed==20U); furi_check(apply_event(&m,&c2)); furi_check(m.committed==48U && !m.pending);
}
int32_t b089_train_worker_prepare_abort_commit_app(void* context) {
    UNUSED(context); check_model(); FuriMessageQueue* in=furi_message_queue_alloc(1U,sizeof(Command)); FuriMessageQueue* out=furi_message_queue_alloc(1U,sizeof(Event));
    WorkerContext wc={.in=in,.out=out,.committed=20U}; FuriThread* th=furi_thread_alloc(); furi_thread_set_name(th,"prepare-commit"); furi_thread_set_stack_size(th,2048U); furi_thread_set_callback(th,worker); furi_thread_set_context(th,&wc); furi_thread_start(th);
    Model m={.committed=20U,.next_id=1U}; send(in,PREPARE,1U,35U); Event e=receive(out); furi_check(apply_event(&m,&e)); furi_check(m.committed==20U && wc.committed==20U);
    send(in,ABORT,1U,0U); e=receive(out); furi_check(apply_event(&m,&e)); furi_check(m.committed==20U && wc.committed==20U);
    send(in,PREPARE,2U,48U); e=receive(out); furi_check(apply_event(&m,&e)); furi_check(m.committed==20U && wc.committed==20U);
    send(in,COMMIT,2U,0U); e=receive(out); furi_check(apply_event(&m,&e)); furi_check(m.committed==48U);
    furi_check(furi_thread_join(th)); furi_check(furi_thread_get_state(th)==FuriThreadStateStopped); furi_check(furi_thread_get_return_code(th)==WORKER_DONE); furi_check(wc.committed==48U);
    furi_check(furi_message_queue_get_count(in)==0U && furi_message_queue_get_count(out)==0U);
    furi_thread_free(th); furi_message_queue_free(out); furi_message_queue_free(in); return 0;
}
'''},
]

def write(n,apps):
    d=D/f'batches/batch_{n:03d}'; p=d/'train_candidates.jsonl'
    with p.open('w') as f:
        for a in apps:
            s=dict(base); s.update({'candidate_id':a['id'],'developer_prompt':a['prompt'],'architectural_explanation':a['explanation'],'exact_answer_files':{'application.fam':f'''App(\n    appid="{a['id']}",\n    name="{a['id']} Worker Protocol",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{a['id']}_app",\n    stack_size=3072,\n    fap_category="Examples",\n)\n''','main.c':a['c']},'initial_broken_files':{}}); RawCandidateSeed.model_validate(s)
            r={'seed':s,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'scenario':a['scenario']}; f.write(json.dumps(r,sort_keys=True)+'\n')
    return p
for n,apps in ((87,APPS87),(89,APPS89)):
    p=write(n,apps); print(n,hashlib.sha256(p.read_bytes()).hexdigest())
