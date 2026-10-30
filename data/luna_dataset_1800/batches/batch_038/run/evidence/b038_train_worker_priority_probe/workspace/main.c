#include <furi.h>
#include <furi/core/thread.h>
#include <stdint.h>
typedef struct { uint32_t packed; FuriThreadPriority observed; uint32_t sum; } Job;
static int32_t normalize(void* context){Job* j=context;if(!j)return -1;j->observed=furi_thread_get_current_priority();j->sum=0U;for(uint8_t i=0U;i<6U;i++)j->sum+=(j->packed>>(i*4U))&0xFU;return j->observed==FuriThreadPriorityLow?0:-2;}
int32_t b038_train_worker_priority_probe_app(void* p){UNUSED(p);Job job={.packed=0xA3210FU};FuriThread* t=furi_thread_alloc_ex("nibble-sum",2048U,normalize,&job);furi_check(t);furi_thread_set_priority(t,FuriThreadPriorityLow);furi_thread_start(t);furi_check(furi_thread_join(t));furi_check(furi_thread_get_state(t)==FuriThreadStateStopped);furi_check(furi_thread_get_return_code(t)==0&&job.observed==FuriThreadPriorityLow&&job.sum==31U);furi_thread_free(t);return 0;}
