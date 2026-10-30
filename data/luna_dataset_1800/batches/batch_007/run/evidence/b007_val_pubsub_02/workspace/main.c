#include <furi.h>
#include <furi/core/pubsub.h>

typedef struct { uint32_t count; uint32_t value; } PubLog;
static void pub_record(const void* message, void* context) { PubLog* log = context; log->count++; log->value = *(const uint32_t*)message; }
static void pub_add(const void* message, void* context) { *(uint32_t*)context += *(const uint32_t*)message; }
static void pub_xor(const void* message, void* context) { *(uint32_t*)context ^= *(const uint32_t*)message; }
int32_t b007_val_pubsub_02_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); PubLog removed = {0}, active = {0};
    FuriPubSubSubscription* a = furi_pubsub_subscribe(pub, pub_record, &removed);
    FuriPubSubSubscription* b = furi_pubsub_subscribe(pub, pub_record, &active); furi_check(a && b);
    furi_pubsub_unsubscribe(pub, a); uint32_t message = 0xA72U; furi_pubsub_publish(pub, &message);
    furi_check(removed.count == 0U && active.count == 1U && active.value == message);
    furi_pubsub_unsubscribe(pub, b); furi_pubsub_free(pub);
    return 0;
}
