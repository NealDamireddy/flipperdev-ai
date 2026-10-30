#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b004_train_mq_01_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(uint8_t));
    uint8_t value = 0U;
    furi_check(furi_message_queue_get(queue, &value, 1U) == FuriStatusErrorTimeout);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_message_queue_free(queue);
    return 0;
}
