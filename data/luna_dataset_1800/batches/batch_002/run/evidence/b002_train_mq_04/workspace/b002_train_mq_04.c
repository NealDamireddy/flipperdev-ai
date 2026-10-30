#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_04_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(2U, sizeof(uint8_t));
    uint8_t got = 0U;
    furi_check(furi_message_queue_get(q, &got, 0U) == FuriStatusErrorResource);
    furi_check(furi_message_queue_get_count(q) == 0U);
    furi_message_queue_free(q);
    return 0;
}
