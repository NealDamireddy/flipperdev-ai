#include <furi.h>

typedef struct {
    FuriSemaphore* pool;
    FuriSemaphore* ready;
    FuriSemaphore* completed;
} PoolWorker;

static int32_t pool_worker(void* context) {
    PoolWorker* w = context;
    if(furi_semaphore_release(w->ready) != FuriStatusOk) return 1;
    if(furi_semaphore_acquire(w->pool, FuriWaitForever) != FuriStatusOk) return 2;
    if(furi_semaphore_release(w->pool) != FuriStatusOk) return 3;
    return furi_semaphore_release(w->completed) == FuriStatusOk ? 0 : 4;
}

int32_t b017_val_semaphore_05_main(void* context) {
    UNUSED(context);
    PoolWorker w = {0};
    w.pool = furi_semaphore_alloc(2U, 2U);
    w.ready = furi_semaphore_alloc(1U, 0U);
    w.completed = furi_semaphore_alloc(1U, 0U);
    furi_check(w.pool && w.ready && w.completed);
    furi_check(furi_semaphore_acquire(w.pool, 0U) == FuriStatusOk);
    furi_check(furi_semaphore_acquire(w.pool, 0U) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 0U);
    PoolWorker* context_ptr = &w;
    FuriThread* worker = furi_thread_alloc_ex("PoolWorker", 1024U, pool_worker, context_ptr);
    furi_check(worker);
    furi_thread_start(worker);
    furi_check(furi_semaphore_acquire(w.ready, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 0U);
    furi_check(furi_semaphore_release(w.pool) == FuriStatusOk);
    furi_check(furi_semaphore_acquire(w.completed, FuriWaitForever) == FuriStatusOk);
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(w.pool) == 1U);
    furi_thread_free(worker);
    furi_check(furi_semaphore_release(w.pool) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 2U);
    furi_semaphore_free(w.completed);
    furi_semaphore_free(w.ready);
    furi_semaphore_free(w.pool);
    return 0;
}
