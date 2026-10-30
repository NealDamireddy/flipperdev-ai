#include <furi.h>
#include <furi/core/message_queue.h>
#include <stdint.h>

typedef struct {
    uint16_t sequence;
    int16_t value;
} SampleEvent;

int32_t b025_train_mq_01_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* queue = furi_message_queue_alloc(4U, sizeof(SampleEvent));

    const SampleEvent incoming[] = {
        {2U, 200}, {1U, 100}, {3U, 300}, {2U, 999},
    };
    const uint16_t expected_sequence[] = {1U, 2U, 3U};
    const int16_t expected_values[] = {100, 200, 300};
    SampleEvent pending = {0U, 0};
    SampleEvent event = {0U, 0};
    SampleEvent committed[3] = {{0U, 0}, {0U, 0}, {0U, 0}};
    bool pending_valid = false;
    size_t committed_count = 0U;
    uint16_t next_sequence = 1U;
    int32_t total = 0;
    bool ok = true;

    for(size_t i = 0; i < sizeof(incoming) / sizeof(incoming[0]); i++) {
        if(furi_message_queue_put(queue, &incoming[i], 0U) != FuriStatusOk) {
            ok = false;
            goto cleanup;
        }
    }

    for(size_t i = 0; i < sizeof(incoming) / sizeof(incoming[0]); i++) {
        if(furi_message_queue_get(queue, &event, 0U) != FuriStatusOk) {
            ok = false;
            goto cleanup;
        }

        if(event.sequence < next_sequence) {
            continue;
        }
        if(event.sequence == next_sequence) {
            committed[committed_count++] = event;
            total += event.value;
            next_sequence++;
            if(pending_valid && pending.sequence == next_sequence) {
                committed[committed_count++] = pending;
                total += pending.value;
                next_sequence++;
                pending_valid = false;
            }
        } else if(event.sequence == (uint16_t)(next_sequence + 1U) && !pending_valid) {
            pending = event;
            pending_valid = true;
        }
    }

    if(pending_valid || committed_count != 3U || total != 600) {
        ok = false;
        goto cleanup;
    }
    for(size_t i = 0; i < 3U; i++) {
        if(committed[i].sequence != expected_sequence[i] ||
           committed[i].value != expected_values[i]) {
            ok = false;
            goto cleanup;
        }
    }

cleanup:
    furi_message_queue_free(queue);
    if(!ok) {
        FURI_LOG_E("QueueSequence", "Reassembly validation failed");
        return 2;
    }
    FURI_LOG_I("QueueSequence", "Committed three contiguous samples; total %ld", (long)total);
    return 0;
}
