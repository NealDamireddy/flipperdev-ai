#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/timer.h>
#include <stdint.h>

typedef struct {
    FuriMessageQueue* queue;
    uint32_t id;
    uint32_t generation;
} TimerContext;

typedef struct {
    uint32_t id;
    uint32_t generation;
} TimerMessage;

static void timer_notify(void* context) {
    TimerContext* timer_context = context;
    TimerMessage message = {
        .id = timer_context->id,
        .generation = timer_context->generation,
    };
    (void)furi_message_queue_put(timer_context->queue, &message, 0U);
}

int32_t b044_train_timer_one_shot_completion_event_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(TimerMessage));
    furi_check(queue != NULL);
    TimerContext context = {.queue = queue, .id = 17U, .generation = 3U};
    FuriTimer* timer = furi_timer_alloc(timer_notify, FuriTimerTypeOnce, &context);
    furi_check(timer != NULL);
    furi_check(furi_timer_start(timer, 1U) == FuriStatusOk);
    TimerMessage message = {0};
    furi_check(furi_message_queue_get(queue, &message, FuriWaitForever) == FuriStatusOk);
    furi_check(message.id == 17U && message.generation == 3U);
    furi_timer_free(timer);
    furi_message_queue_free(queue);
    return 0;
}
