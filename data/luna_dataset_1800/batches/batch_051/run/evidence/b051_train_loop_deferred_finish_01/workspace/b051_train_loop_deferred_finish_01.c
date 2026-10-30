#include <furi.h>
#include <furi/core/event_loop.h>
#include <furi/core/message_queue.h>

typedef struct {
    FuriEventLoop* loop;
    uint32_t count;
    uint32_t sum;
    bool completion_ran;
} Completion;

static void finish_batch(void* context) {
    Completion* completion = context;
    furi_check(completion->count == 3U);
    furi_check(completion->sum == 42U);
    completion->completion_ran = true;
    furi_event_loop_stop(completion->loop);
}

static void collect_records(FuriEventLoopObject* object, void* context) {
    Completion* completion = context;
    FuriMessageQueue* queue = (FuriMessageQueue*)object;
    uint16_t record = 0U;
    while(furi_message_queue_get(queue, &record, 0U) == FuriStatusOk) {
        completion->count++;
        completion->sum += record;
    }
    if(completion->count == 3U) {
        furi_event_loop_pend_callback(completion->loop, finish_batch, completion);
    }
}

int32_t b051_train_loop_deferred_finish_01_app(void* context) {
    UNUSED(context);
    FuriEventLoop* loop = furi_event_loop_alloc();
    FuriMessageQueue* queue = furi_message_queue_alloc(3U, sizeof(uint16_t));
    Completion completion = {.loop = loop, .count = 0U, .sum = 0U, .completion_ran = false};
    const uint16_t records[] = {11U, 17U, 14U};
    for(size_t i = 0U; i < COUNT_OF(records); ++i) {
        furi_check(furi_message_queue_put(queue, &records[i], 0U) == FuriStatusOk);
    }
    furi_event_loop_subscribe_message_queue(
        loop, queue, FuriEventLoopEventIn, collect_records, &completion);
    furi_event_loop_run(loop);
    furi_event_loop_unsubscribe(loop, (FuriEventLoopObject*)queue);
    furi_check(completion.completion_ran);
    furi_message_queue_free(queue);
    furi_event_loop_free(loop);
    return 0;
}
