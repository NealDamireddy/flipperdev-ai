#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b004_train_mq_03_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(uint8_t));
    uint8_t value = 8U;
    furi_check(furi_message_queue_put(queue, &value, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, NULL, 0U) == FuriStatusErrorParameter);
    furi_check(furi_message_queue_get_count(queue) == 1U);
    furi_message_queue_free(queue);
    return 0;
}
