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

int32_t b044_train_timer_rearm_new_generation_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(TimerMessage));
    furi_check(queue != NULL);
    TimerContext context = {.queue = queue, .id = 33U, .generation = 1U};
    FuriTimer* timer = furi_timer_alloc(timer_notify, FuriTimerTypeOnce, &context);
    furi_check(timer != NULL);
    furi_check(furi_timer_start(timer, FuriWaitForever - 1U) == FuriStatusOk);
    furi_check(furi_timer_stop(timer) == FuriStatusOk);
    furi_timer_flush();
    TimerMessage old_message = {0};
    FuriStatus status = FuriStatusOk;
    uint32_t old_count = 0U;
    while((status = furi_message_queue_get(queue, &old_message, 0U)) == FuriStatusOk) {
        furi_check(old_message.id == 33U && old_message.generation == 1U);
        old_count++;
    }
    furi_check(status == FuriStatusErrorResource);
    furi_check(old_count <= 1U);
    context.generation = 2U;
    furi_check(furi_timer_start(timer, 1U) == FuriStatusOk);
    TimerMessage new_message = {0};
    furi_check(furi_message_queue_get(queue, &new_message, FuriWaitForever) == FuriStatusOk);
    furi_check(new_message.id == 33U && new_message.generation == 2U);
    furi_timer_free(timer);
    furi_message_queue_free(queue);
    return 0;
}
