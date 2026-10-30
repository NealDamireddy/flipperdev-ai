#include <furi.h>
#include <furi/core/pubsub.h>
#include <lib/toolbox/value_index.h>
#include <lib/toolbox/float_tools.h>

typedef struct { int32_t channel; float value; } Measurement;
typedef struct { Measurement message; uint32_t count; } Staging;
static void stage_message(const void* message, void* context) { Staging* s = context; s->message = *(const Measurement*)message; s->count++; }
int32_t b009_val_telemetry_03_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); Staging staged = {0};
    FuriPubSubSubscription* sub = furi_pubsub_subscribe(pub, stage_message, &staged); furi_check(sub);
    const int32_t channels[] = {4, 9}; uint32_t stable = 0U, drift = 0U; float previous = 0.0f;
    const float readings[] = {4.0f, 4.000000476837158203125f, 4.01f};
    for(size_t i = 0; i < 3U; i++) {
        Measurement m = {.channel = 4, .value = readings[i]}; furi_pubsub_publish(pub, &m);
        size_t index = value_index_int32(staged.message.channel, channels, 2U); furi_check(channels[index] == staged.message.channel);
        if(i != 0U) { if(float_is_equal(staged.message.value, previous)) stable++; else drift++; }
        previous = staged.message.value;
    }
    furi_check(staged.count == 3U && stable == 1U && drift == 1U);
    furi_pubsub_unsubscribe(pub, sub); furi_pubsub_free(pub);
    return 0;
}
