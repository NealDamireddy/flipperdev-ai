#include <furi.h>
#include <furi/core/thread.h>
#include <stdint.h>

typedef struct { const uint16_t* samples; size_t count; uint16_t minimum, maximum; uint32_t mean; size_t outliers; } Work;
static int32_t summarize(void* context) {
    Work* w=context; if(!w||!w->samples||w->count==0U)return -1;
    uint32_t sum=0U; w->minimum=UINT16_MAX; w->maximum=0U; w->outliers=0U;
    for(size_t i=0U;i<w->count;i++) { uint16_t x=w->samples[i]; if(x<w->minimum)w->minimum=x; if(x>w->maximum)w->maximum=x; sum+=x; if(x<100U||x>900U)w->outliers++; }
    w->mean=sum/(uint32_t)w->count; return 0;
}
int32_t b038_train_worker_window_stats_app(void* p) {
    UNUSED(p); const uint16_t samples[]={80U,120U,450U,900U,901U,300U,700U,649U};
    Work work={.samples=samples,.count=COUNT_OF(samples)};
    FuriThread* thread=furi_thread_alloc_ex("sample-summary",2048U,summarize,&work); furi_check(thread);
    furi_thread_set_priority(thread,FuriThreadPriorityNormal); furi_thread_start(thread);
    furi_check(furi_thread_join(thread));
    furi_check(furi_thread_get_state(thread)==FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(thread)==0);
    furi_check(work.minimum==80U&&work.maximum==901U&&work.mean==512U&&work.outliers==2U);
    furi_thread_free(thread); return 0;
}
