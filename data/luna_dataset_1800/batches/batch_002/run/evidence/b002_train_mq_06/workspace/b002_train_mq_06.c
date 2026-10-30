#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_06_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(1U, sizeof(uint8_t));
    furi_check(furi_message_queue_put(q, NULL, 0U) == FuriStatusErrorParameter);
    furi_check(furi_message_queue_get_count(q) == 0U);
    furi_message_queue_free(q);
    return 0;
}
