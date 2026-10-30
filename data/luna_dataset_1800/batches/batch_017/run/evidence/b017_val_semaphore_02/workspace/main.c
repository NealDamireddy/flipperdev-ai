#include <furi.h>

typedef struct {
    FuriSemaphore* request;
    FuriSemaphore* acknowledgement;
} Rendezvous;

static int32_t rendezvous_worker(void* context) {
    Rendezvous* r = context;
    if(furi_semaphore_release(r->request) != FuriStatusOk) return 1;
    return furi_semaphore_acquire(r->acknowledgement, FuriWaitForever) == FuriStatusOk ? 0 : 2;
}

int32_t b017_val_semaphore_02_main(void* context) {
    UNUSED(context);
    Rendezvous r = {0};
    r.request = furi_semaphore_alloc(1U, 0U);
    r.acknowledgement = furi_semaphore_alloc(1U, 0U);
    furi_check(r.request && r.acknowledgement);
    FuriThread* worker = furi_thread_alloc_ex("RequestWorker", 1024U, rendezvous_worker, &r);
    furi_check(worker);
    furi_thread_start(worker);
    furi_check(furi_semaphore_acquire(r.request, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_semaphore_release(r.acknowledgement) == FuriStatusOk);
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(r.request) == 0U);
    furi_check(furi_semaphore_get_count(r.acknowledgement) == 0U);
    furi_thread_free(worker);
    furi_semaphore_free(r.acknowledgement);
    furi_semaphore_free(r.request);
    return 0;
}
