#include <furi.h>
#include <furi/core/pubsub.h>

typedef struct { uint32_t count; uint32_t value; } PubLog;
static void pub_record(const void* message, void* context) { PubLog* log = context; log->count++; log->value = *(const uint32_t*)message; }
static void pub_add(const void* message, void* context) { *(uint32_t*)context += *(const uint32_t*)message; }
static void pub_xor(const void* message, void* context) { *(uint32_t*)context ^= *(const uint32_t*)message; }
int32_t b007_val_pubsub_03_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); uint32_t first = 4U;
    furi_pubsub_publish(pub, &first); PubLog log = {0};
    FuriPubSubSubscription* sub = furi_pubsub_subscribe(pub, pub_record, &log); furi_check(sub);
    uint32_t second = 0x1B3U; furi_pubsub_publish(pub, &second);
    furi_check(log.count == 1U && log.value == second); furi_pubsub_unsubscribe(pub, sub); furi_pubsub_free(pub);
    return 0;
}
