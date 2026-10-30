#include <furi.h>
#include <furi/core/thread.h>
#include <stdint.h>

typedef struct { const uint8_t* bytes; size_t count; uint32_t sum; size_t sentinels; } Audit;
static int32_t audit_record(void* context) {
    Audit* a=context; if(!a||!a->bytes)return -1; a->sum=0U; a->sentinels=0U;
    for(size_t i=0U;i<a->count;i++){a->sum+=a->bytes[i];if(a->bytes[i]==0xFFU)a->sentinels++;}
    return 0;
}
int32_t b038_train_worker_dual_audit_app(void* p) {
    UNUSED(p); const uint8_t left[]={1U,0xFFU,3U,4U},right[]={10U,20U,0xFFU};
    Audit a={.bytes=left,.count=COUNT_OF(left)},b={.bytes=right,.count=COUNT_OF(right)};
    FuriThread* ta=furi_thread_alloc_ex("audit-left",2048U,audit_record,&a);
    FuriThread* tb=furi_thread_alloc_ex("audit-right",2048U,audit_record,&b); furi_check(ta&&tb);
    furi_thread_set_priority(ta,FuriThreadPriorityNormal); furi_thread_set_priority(tb,FuriThreadPriorityNormal);
    furi_thread_start(ta); furi_thread_start(tb);
    furi_check(furi_thread_join(ta)); furi_check(furi_thread_join(tb));
    furi_check(furi_thread_get_return_code(ta)==0&&furi_thread_get_return_code(tb)==0);
    furi_check(a.sum==263U&&a.sentinels==1U&&b.sum==285U&&b.sentinels==1U);
    furi_thread_free(ta); furi_thread_free(tb); return 0;
}
