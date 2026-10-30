#include <furi.h>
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
