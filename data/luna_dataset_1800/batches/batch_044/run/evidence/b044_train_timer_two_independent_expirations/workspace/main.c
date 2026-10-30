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

int32_t b044_train_timer_two_independent_expirations_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(TimerMessage));
    furi_check(queue != NULL);
    TimerContext first_context = {.queue = queue, .id = 51U, .generation = 1U};
    TimerContext second_context = {.queue = queue, .id = 52U, .generation = 1U};
    FuriTimer* first = furi_timer_alloc(timer_notify, FuriTimerTypeOnce, &first_context);
    FuriTimer* second = furi_timer_alloc(timer_notify, FuriTimerTypeOnce, &second_context);
    furi_check(first != NULL && second != NULL);
    furi_check(furi_timer_start(first, 1U) == FuriStatusOk);
    furi_check(furi_timer_start(second, 1U) == FuriStatusOk);
    uint32_t seen = 0U;
    for(size_t i = 0U; i < 2U; i++) {
        TimerMessage message = {0};
        furi_check(furi_message_queue_get(queue, &message, FuriWaitForever) == FuriStatusOk);
        if(message.id == 51U) {
            furi_check((seen & 1U) == 0U && message.generation == 1U);
            seen |= 1U;
        } else if(message.id == 52U) {
            furi_check((seen & 2U) == 0U && message.generation == 1U);
            seen |= 2U;
        } else {
            furi_check(false);
        }
    }
    furi_check(seen == 3U);
    furi_timer_free(first);
    furi_timer_free(second);
    furi_message_queue_free(queue);
    return 0;
}
