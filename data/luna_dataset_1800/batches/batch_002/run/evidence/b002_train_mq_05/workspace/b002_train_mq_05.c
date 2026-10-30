#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_05_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(2U, sizeof(uint8_t));
    uint8_t value = 5U;
    furi_check(furi_message_queue_put(q, &value, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_get_count(q) == 1U);
    furi_check(furi_message_queue_reset(q) == FuriStatusOk);
    furi_check(furi_message_queue_get_count(q) == 0U);
    furi_check(furi_message_queue_get_space(q) == 2U);
    furi_message_queue_free(q);
    return 0;
}
