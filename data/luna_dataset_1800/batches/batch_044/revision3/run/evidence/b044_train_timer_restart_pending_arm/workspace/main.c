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

int32_t b044_train_timer_restart_pending_arm_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(TimerMessage));
    TimerContext context = {.queue = queue, .id = 44U, .generation = 5U};
    FuriTimer* timer = furi_timer_alloc(timer_notify, FuriTimerTypeOnce, &context);
    furi_check(furi_timer_start(timer, 1U) == FuriStatusOk);
    TimerMessage first_message = {0};
    furi_check(furi_message_queue_get(queue, &first_message, FuriWaitForever) == FuriStatusOk);
    furi_check(first_message.id == 44U && first_message.generation == 5U);
    furi_timer_flush();
    context.generation = 6U;
    furi_check(furi_timer_restart(timer, 1U) == FuriStatusOk);
    furi_timer_flush();
    TimerMessage second_message = {0};
    furi_check(furi_message_queue_get(queue, &second_message, FuriWaitForever) == FuriStatusOk);
    furi_check(second_message.id == 44U && second_message.generation == 6U);
    furi_timer_free(timer);
    furi_message_queue_free(queue);
    return 0;
}
