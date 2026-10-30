#include <furi.h>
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
