#include <furi.h>
#include <furi/core/pubsub.h>
#include <lib/toolbox/value_index.h>

static void stage_id(const void* message, void* context) { *(int32_t*)context = *(const int32_t*)message; }
int32_t b009_val_telemetry_02_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); int32_t staged_id = 0; uint32_t received = 0U;
    FuriPubSubSubscription* sub = furi_pubsub_subscribe(pub, stage_id, &staged_id); furi_check(sub);
    const int32_t configured[] = {3, 8, 12}; int32_t incoming = 17; furi_pubsub_publish(pub, &incoming);
    size_t index = value_index_int32(staged_id, configured, 3U); bool known = configured[index] == staged_id;
    if(known) received++;
    furi_check(staged_id == incoming && !known && received == 0U);
    furi_pubsub_unsubscribe(pub, sub); furi_pubsub_free(pub);
    return 0;
}
