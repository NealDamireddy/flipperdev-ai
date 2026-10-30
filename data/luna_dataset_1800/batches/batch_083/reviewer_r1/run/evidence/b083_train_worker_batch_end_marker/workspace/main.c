#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { SAMPLE_COUNT = 4U, PRODUCED_COUNT = 4 };
enum { MESSAGE_SAMPLE = 1U, MESSAGE_END = 2U };

typedef struct { uint32_t kind; uint32_t sequence; uint32_t value; } StreamMessage;
typedef struct { FuriMessageQueue* output; } ProducerContext;

static const uint32_t sample_values[SAMPLE_COUNT] = {6U, 11U, 17U, 20U};

static int32_t batch_producer(void* context) {
    ProducerContext* producer = context;
    furi_check(producer != NULL);
    for(uint32_t i = 0U; i < SAMPLE_COUNT; i++) {
        StreamMessage message = {
            .kind = MESSAGE_SAMPLE,
            .sequence = i + 1U,
            .value = sample_values[i],
        };
        furi_check(furi_message_queue_put(producer->output, &message, 0U) == FuriStatusOk);
    }
    StreamMessage end = {.kind = MESSAGE_END, .sequence = SAMPLE_COUNT, .value = 0U};
    furi_check(furi_message_queue_put(producer->output, &end, 0U) == FuriStatusOk);
    return PRODUCED_COUNT;
}

static bool consume_sample(
    const StreamMessage* message,
    uint32_t* expected_sequence,
    uint32_t* count,
    uint32_t* total) {
    if(message == NULL || expected_sequence == NULL || count == NULL || total == NULL) {
        return false;
    }
    if(message->kind != MESSAGE_SAMPLE || message->sequence != *expected_sequence) {
        return false;
    }
    *total += message->value;
    (*count)++;
    (*expected_sequence)++;
    return true;
}

int32_t b083_train_worker_batch_end_marker_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* output = furi_message_queue_alloc(SAMPLE_COUNT + 1U, sizeof(StreamMessage));
    ProducerContext producer_context = {.output = output};
    FuriThread* producer = furi_thread_alloc();
    furi_thread_set_name(producer, "finite-batch");
    furi_thread_set_stack_size(producer, 2048U);
    furi_thread_set_callback(producer, batch_producer);
    furi_thread_set_context(producer, &producer_context);
    furi_thread_start(producer);

    uint32_t expected_sequence = 1U;
    uint32_t count = 0U;
    uint32_t total = 0U;
    bool ended = false;
    while(!ended) {
        StreamMessage message = {0};
        furi_check(furi_message_queue_get(output, &message, FuriWaitForever) == FuriStatusOk);
        if(message.kind == MESSAGE_END) {
            furi_check(message.sequence == SAMPLE_COUNT);
            ended = true;
        } else {
            furi_check(consume_sample(&message, &expected_sequence, &count, &total));
        }
    }

    furi_check(furi_thread_join(producer));
    furi_check(furi_thread_get_state(producer) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(producer) == PRODUCED_COUNT);
    furi_check(count == SAMPLE_COUNT && total == 54U);
    furi_check(furi_message_queue_get_count(output) == 0U);
    furi_thread_free(producer);
    furi_message_queue_free(output);
    return 0;
}
