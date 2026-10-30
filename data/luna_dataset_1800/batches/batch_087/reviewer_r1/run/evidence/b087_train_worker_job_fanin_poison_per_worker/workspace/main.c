#include <furi.h>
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
