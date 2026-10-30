#include <furi.h>

typedef struct {
    FuriSemaphore* lock;
    uint32_t* counter;
    uint32_t iterations;
} CounterWorker;

static int32_t counter_worker(void* context) {
    CounterWorker* w = context;
    for(uint32_t i = 0U; i < w->iterations; ++i) {
        if(furi_semaphore_acquire(w->lock, FuriWaitForever) != FuriStatusOk) return 1;
        *w->counter += 1U;
        if(furi_semaphore_release(w->lock) != FuriStatusOk) return 2;
    }
    return 0;
}

int32_t b017_val_semaphore_04_main(void* context) {
    UNUSED(context);
    FuriSemaphore* lock = furi_semaphore_alloc(1U, 1U);
    furi_check(lock);
    uint32_t counter = 0U;
    CounterWorker contexts[2] = {
        {.lock = lock, .counter = &counter, .iterations = 12U},
        {.lock = lock, .counter = &counter, .iterations = 12U},
    };
    FuriThread* workers[2] = {0};
    for(uint32_t i = 0U; i < 2U; ++i) {
        workers[i] = furi_thread_alloc_ex("CounterWorker", 1024U, counter_worker, &contexts[i]);
        furi_check(workers[i]);
        furi_thread_start(workers[i]);
    }
    for(uint32_t i = 0U; i < 2U; ++i) {
        furi_thread_join(workers[i]);
        furi_check(furi_thread_get_return_code(workers[i]) == 0);
        furi_thread_free(workers[i]);
    }
    furi_check(counter == 24U);
    furi_check(furi_semaphore_get_count(lock) == 1U);
    furi_semaphore_free(lock);
    return 0;
}
