#include <furi.h>
#include #include <furi/core/message_queue.h>

int32_t b002_train_mq_03_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* q = furi_message_queue_alloc(1U, sizeof(uint8_t));
    uint8_t first = 7U, second = 9U, got = 0U;
    furi_check(furi_message_queue_put(q, &first, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(q, &second, 0U) == FuriStatusErrorResource);
    furi_check(furi_message_queue_get_count(q) == 1U);
    furi_check(furi_message_queue_get_space(q) == 0U);
    furi_check(furi_message_queue_get(q, &got, 0U) == FuriStatusOk && got == first);
    furi_message_queue_free(q);
    return 0;
}
