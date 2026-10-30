#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_01_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(3U, sizeof(uint16_t));
    furi_check(q != NULL);
    furi_check(furi_message_queue_get_capacity(q) == 3U);
    furi_check(furi_message_queue_get_message_size(q) == sizeof(uint16_t));
    furi_check(furi_message_queue_get_count(q) == 0U);
    furi_check(furi_message_queue_get_space(q) == 3U);
    furi_message_queue_free(q);
    return 0;
}
