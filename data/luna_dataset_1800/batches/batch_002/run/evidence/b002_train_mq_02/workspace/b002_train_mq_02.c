#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_02_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(2U, sizeof(uint32_t));
    uint32_t a = 0x12345678U, b = 0xAABBCCDDU, got = 0U;
    furi_check(furi_message_queue_put(q, &a, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(q, &b, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_get_count(q) == 2U);
    furi_check(furi_message_queue_get(q, &got, 0U) == FuriStatusOk && got == a);
    furi_check(furi_message_queue_get(q, &got, 0U) == FuriStatusOk && got == b);
    furi_check(furi_message_queue_get_count(q) == 0U);
    furi_message_queue_free(q);
    return 0;
}
