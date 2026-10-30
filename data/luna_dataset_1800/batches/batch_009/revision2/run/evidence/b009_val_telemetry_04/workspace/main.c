#include <furi.h>
#include <furi/core/pubsub.h>
#include <lib/toolbox/value_index.h>
#include <lib/toolbox/float_tools.h>
#include <math.h>

static void stage_float(const void* message, void* context) { *(float*)context = *(const float*)message; }
int32_t b009_val_telemetry_04_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); float staged = 0.0f;
    FuriPubSubSubscription* sub = furi_pubsub_subscribe(pub, stage_float, &staged); furi_check(sub);
    const float profiles[] = {10.0f, 100.0f}; uint32_t canonicalize = 0U;
    const float requests[] = {100.9f, 100.0f};
    for(size_t i = 0; i < 2U; i++) {
        furi_pubsub_publish(pub, (void*)&requests[i]); size_t index = value_index_float(staged, profiles, 2U);
        furi_check(index == 1U); if(!float_is_equal(staged, profiles[index])) canonicalize++;
    }
    furi_check(canonicalize == 1U); furi_pubsub_unsubscribe(pub, sub); furi_pubsub_free(pub);
    return 0;
}
