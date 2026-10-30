#include <furi.h>
#include <furi/core/event_loop.h>
#include <furi/core/message_queue.h>

typedef struct {
    FuriEventLoop* loop;
    uint32_t count;
    uint32_t checksum;
} WorkBatch;

static void drain_work(FuriEventLoopObject* object, void* context) {
    WorkBatch* batch = context;
    FuriMessageQueue* queue = (FuriMessageQueue*)object;
    uint32_t item = 0U;
    while(furi_message_queue_get(queue, &item, 0U) == FuriStatusOk) {
        batch->count++;
        batch->checksum = (batch->checksum * 33U) ^ item;
    }
    if(batch->count == 4U) {
        furi_event_loop_stop(batch->loop);
    }
}

int32_t b051_train_loop_edge_batch_01_app(void* context) {
    UNUSED(context);
    FuriEventLoop* loop = furi_event_loop_alloc();
    FuriMessageQueue* queue = furi_message_queue_alloc(4U, sizeof(uint32_t));
    WorkBatch batch = {.loop = loop, .count = 0U, .checksum = 0U};
    furi_event_loop_subscribe_message_queue(
        loop, queue, FuriEventLoopEventIn | FuriEventLoopEventFlagEdge, drain_work, &batch);
    const uint32_t items[] = {3U, 5U, 8U, 13U};
    for(size_t i = 0U; i < COUNT_OF(items); ++i) {
        furi_check(furi_message_queue_put(queue, &items[i], 0U) == FuriStatusOk);
    }
    furi_event_loop_run(loop);
    furi_event_loop_unsubscribe(loop, (FuriEventLoopObject*)queue);
    furi_check(batch.count == COUNT_OF(items));
    furi_check(batch.checksum == 113517U);
    furi_message_queue_free(queue);
    furi_event_loop_free(loop);
    return 0;
}
