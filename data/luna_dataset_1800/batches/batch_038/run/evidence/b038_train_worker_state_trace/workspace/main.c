#include <furi.h>
#include <furi/core/thread.h>
typedef struct { FuriThreadState states[3]; size_t count; } Trace;
static int32_t fixed_job(void* context){UNUSED(context);return 23;}
static void record_state(FuriThread* thread,FuriThreadState state,void* context){UNUSED(thread);if(state==FuriThreadStateStopped)return;Trace* t=context;if(t->count<COUNT_OF(t->states))t->states[t->count++]=state;}
int32_t b038_train_worker_state_trace_app(void* p){
 UNUSED(p);Trace trace={.count=0U};
 FuriThread* t=furi_thread_alloc_ex("state-trace",2048U,fixed_job,NULL);furi_check(t);furi_thread_set_priority(t,FuriThreadPriorityNormal);furi_thread_set_state_context(t,&trace);furi_thread_set_state_callback(t,record_state);
 furi_thread_start(t);furi_check(furi_thread_join(t));
 furi_check(trace.count==3U&&trace.states[0]==FuriThreadStateStarting&&trace.states[1]==FuriThreadStateRunning&&trace.states[2]==FuriThreadStateStopping);
 furi_check(furi_thread_get_state(t)==FuriThreadStateStopped&&furi_thread_get_return_code(t)==23);
 furi_thread_free(t);return 0;
}
