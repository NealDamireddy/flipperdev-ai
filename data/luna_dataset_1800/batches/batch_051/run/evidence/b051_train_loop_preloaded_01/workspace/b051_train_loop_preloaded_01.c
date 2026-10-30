#include <furi.h>
#include <furi/core/event_loop.h>
#include <furi/core/message_queue.h>

typedef struct {
    FuriEventLoop* loop;
    uint32_t count;
    uint32_t weighted_total;
} Batch;

static void queue_ready(FuriEventLoopObject* object, void* context) {
    Batch* batch = context;
    FuriMessageQueue* queue = (FuriMessageQueue*)object;
    uint16_t job = 0U;
    while(furi_message_queue_get(queue, &job, 0U) == FuriStatusOk) {
        batch->count++;
        batch->weighted_total += (uint32_t)job * batch->count;
    }
    if(batch->count == 3U) {
        furi_event_loop_stop(batch->loop);
    }
}

int32_t b051_train_loop_preloaded_01_app(void* context) {
    UNUSED(context);
    FuriEventLoop* loop = furi_event_loop_alloc();
    FuriMessageQueue* queue = furi_message_queue_alloc(3U, sizeof(uint16_t));
    const uint16_t jobs[] = {4U, 7U, 2U};
    for(size_t i = 0U; i < COUNT_OF(jobs); ++i) {
        furi_check(furi_message_queue_put(queue, &jobs[i], 0U) == FuriStatusOk);
    }
    Batch batch = {.loop = loop, .count = 0U, .weighted_total = 0U};
    furi_event_loop_subscribe_message_queue(
        loop, queue, FuriEventLoopEventIn, queue_ready, &batch);
    furi_event_loop_run(loop);
    furi_event_loop_unsubscribe(loop, (FuriEventLoopObject*)queue);
    furi_check(batch.count == 3U);
    furi_check(batch.weighted_total == 24U);
    furi_message_queue_free(queue);
    furi_event_loop_free(loop);
    return 0;
}
