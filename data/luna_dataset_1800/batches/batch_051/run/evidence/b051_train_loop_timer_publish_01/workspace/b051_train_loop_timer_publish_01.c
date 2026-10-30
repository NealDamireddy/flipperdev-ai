#include <furi.h>
#include <furi/core/event_loop.h>
#include <furi/core/event_loop_timer.h>
#include <furi/core/message_queue.h>

typedef struct {
    FuriEventLoop* loop;
    FuriEventLoopTimer* timer;
    uint32_t aggregate;
    uint32_t published;
    uint32_t publish_count;
} Publisher;

static void publish_snapshot(void* context) {
    Publisher* publisher = context;
    publisher->published = publisher->aggregate;
    publisher->publish_count++;
    furi_event_loop_stop(publisher->loop);
}

static void collect_samples(FuriEventLoopObject* object, void* context) {
    Publisher* publisher = context;
    FuriMessageQueue* queue = (FuriMessageQueue*)object;
    uint16_t sample = 0U;
    bool received = false;
    while(furi_message_queue_get(queue, &sample, 0U) == FuriStatusOk) {
        publisher->aggregate += sample;
        received = true;
    }
    if(received) {
        furi_event_loop_timer_start(publisher->timer, 5U);
    }
}

int32_t b051_train_loop_timer_publish_01_app(void* context) {
    UNUSED(context);
    FuriEventLoop* loop = furi_event_loop_alloc();
    FuriMessageQueue* queue = furi_message_queue_alloc(4U, sizeof(uint16_t));
    Publisher publisher = {.loop = loop, .timer = NULL, .aggregate = 0U, .published = 0U, .publish_count = 0U};
    publisher.timer = furi_event_loop_timer_alloc(
        loop, publish_snapshot, FuriEventLoopTimerTypeOnce, &publisher);
    const uint16_t samples[] = {120U, 85U, 95U, 100U};
    for(size_t i = 0U; i < COUNT_OF(samples); ++i) {
        furi_check(furi_message_queue_put(queue, &samples[i], 0U) == FuriStatusOk);
    }
    furi_event_loop_subscribe_message_queue(
        loop, queue, FuriEventLoopEventIn, collect_samples, &publisher);
    furi_event_loop_run(loop);
    furi_event_loop_unsubscribe(loop, (FuriEventLoopObject*)queue);
    furi_check(publisher.published == 400U);
    furi_check(publisher.publish_count == 1U);
    furi_message_queue_free(queue);
    furi_event_loop_timer_free(publisher.timer);
    furi_event_loop_free(loop);
    return 0;
}
