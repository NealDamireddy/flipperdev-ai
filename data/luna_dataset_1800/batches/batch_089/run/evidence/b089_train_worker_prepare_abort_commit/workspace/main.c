#include <furi.h>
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
