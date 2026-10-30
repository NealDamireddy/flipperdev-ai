#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b004_train_mq_04_app(void* p) {
    UNUSED(p);
    typedef struct { uint8_t tag; uint16_t sequence; } Packet;
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(Packet));
    Packet sent = {.tag = 0xA5U, .sequence = 513U};
    Packet received = {0};
    furi_check(furi_message_queue_get_message_size(queue) == sizeof(Packet));
    furi_check(furi_message_queue_put(queue, &sent, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, &received, 0U) == FuriStatusOk);
    furi_check(received.tag == sent.tag && received.sequence == sent.sequence);
    furi_message_queue_free(queue);
    return 0;
}
