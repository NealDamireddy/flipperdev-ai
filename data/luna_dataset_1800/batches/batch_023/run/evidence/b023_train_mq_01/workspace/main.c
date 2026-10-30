#include <furi.h>
#include <furi/core/message_queue.h>
#include <stdint.h>

typedef struct {
    uint32_t sequence;
    uint32_t payload;
} QueueRecord;

int32_t b023_train_mq_01_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* queue = furi_message_queue_alloc(3U, sizeof(QueueRecord));
    if(!queue) return 1;

    const QueueRecord sent[4] = {{10U, 0xA0U}, {20U, 0xB1U}, {30U, 0xC2U}, {40U, 0xD3U}};
    QueueRecord received = {0U, 0U};
    const uint32_t expected[] = {10U, 20U, 30U, 40U};
    bool ok = true;

    for(size_t i = 0; i < 3U; i++) {
        if(furi_message_queue_put(queue, &sent[i], 0U) != FuriStatusOk) {
            ok = false;
            goto cleanup;
        }
    }

    if(furi_message_queue_get(queue, &received, 0U) != FuriStatusOk ||
       received.sequence != expected[0] || received.payload != sent[0].payload) {
        ok = false;
        goto cleanup;
    }

    if(furi_message_queue_put(queue, &sent[3], 0U) != FuriStatusOk) {
        ok = false;
        goto cleanup;
    }

    for(size_t i = 1U; i < 4U; i++) {
        if(furi_message_queue_get(queue, &received, 0U) != FuriStatusOk ||
           received.sequence != expected[i] || received.payload != sent[i].payload) {
            ok = false;
            goto cleanup;
        }
    }

cleanup:
    furi_message_queue_free(queue);
    if(!ok) {
        FURI_LOG_E("QueueReuse", "FIFO validation failed");
        return 2;
    }
    FURI_LOG_I("QueueReuse", "FIFO preserved through freed-slot reuse");
    return 0;
}
