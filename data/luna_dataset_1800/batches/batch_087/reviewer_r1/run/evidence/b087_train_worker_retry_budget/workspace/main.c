#include <furi.h>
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
