#include <furi.h>
#include <furi/core/pubsub.h>
#include <lib/toolbox/value_index.h>
#include <lib/toolbox/float_tools.h>

typedef struct { int32_t channel; float value; } Measurement;
typedef struct { Measurement message; uint32_t count; } Staging;
static void stage_message(const void* message, void* context) { Staging* s = context; s->message = *(const Measurement*)message; s->count++; }
int32_t b009_val_telemetry_01_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); Staging staged = {0};
    FuriPubSubSubscription* sub = furi_pubsub_subscribe(pub, stage_message, &staged); furi_check(sub);
    const int32_t channels[] = {3, 8, 12}; const float reference[] = {10.0f, 20.0f, 30.0f};
    Measurement input = {.channel = 8, .value = 20.0000019073486328125f}; furi_pubsub_publish(pub, &input);
    size_t index = value_index_int32(staged.message.channel, channels, 3U);
    furi_check(staged.count == 1U && channels[index] == staged.message.channel);
    furi_check(float_is_equal(staged.message.value, reference[index]));
    furi_pubsub_unsubscribe(pub, sub); furi_pubsub_free(pub);
    return 0;
}
