#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b004_train_mq_02_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(uint8_t));
    uint8_t first = 11U, second = 12U, received = 0U;
    furi_check(furi_message_queue_put(queue, &first, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &second, 1U) == FuriStatusErrorTimeout);
    furi_check(furi_message_queue_get_count(queue) == 1U);
    furi_check(furi_message_queue_get(queue, &received, 0U) == FuriStatusOk);
    furi_check(received == first);
    furi_message_queue_free(queue);
    return 0;
}
