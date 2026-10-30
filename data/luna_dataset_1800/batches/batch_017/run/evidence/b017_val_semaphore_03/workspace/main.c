#include <furi.h>

typedef struct {
    FuriSemaphore* completed;
    uint32_t* result;
    uint32_t value;
} WorkerContext;

static int32_t completion_worker(void* context) {
    WorkerContext* w = context;
    *w->result = w->value * 3U + 1U;
    return furi_semaphore_release(w->completed) == FuriStatusOk ? 0 : 1;
}

int32_t b017_val_semaphore_03_main(void* context) {
    UNUSED(context);
    FuriSemaphore* completed = furi_semaphore_alloc(3U, 0U);
    furi_check(completed);
    uint32_t results[3] = {0U, 0U, 0U};
    WorkerContext contexts[3] = {
        {.completed = completed, .result = &results[0], .value = 2U},
        {.completed = completed, .result = &results[1], .value = 5U},
        {.completed = completed, .result = &results[2], .value = 8U},
    };
    FuriThread* workers[3] = {0};
    for(uint32_t i = 0U; i < 3U; ++i) {
        workers[i] = furi_thread_alloc_ex("FanInWorker", 1024U, completion_worker, &contexts[i]);
        furi_check(workers[i]);
        furi_thread_start(workers[i]);
    }
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_check(furi_semaphore_acquire(completed, FuriWaitForever) == FuriStatusOk);
    }
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_thread_join(workers[i]);
        furi_check(furi_thread_get_return_code(workers[i]) == 0);
        furi_thread_free(workers[i]);
    }
    furi_check(results[0] == 7U && results[1] == 16U && results[2] == 25U);
    furi_check(furi_semaphore_get_count(completed) == 0U);
    furi_semaphore_free(completed);
    return 0;
}
