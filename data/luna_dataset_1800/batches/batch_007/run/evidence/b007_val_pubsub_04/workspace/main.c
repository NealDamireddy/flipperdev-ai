#include <furi.h>
#include <furi/core/pubsub.h>

typedef struct { uint32_t count; uint32_t value; } PubLog;
static void pub_record(const void* message, void* context) { PubLog* log = context; log->count++; log->value = *(const uint32_t*)message; }
static void pub_add(const void* message, void* context) { *(uint32_t*)context += *(const uint32_t*)message; }
static void pub_xor(const void* message, void* context) { *(uint32_t*)context ^= *(const uint32_t*)message; }
int32_t b007_val_pubsub_04_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub); PubLog left = {0}, right = {0};
    FuriPubSubSubscription* a = furi_pubsub_subscribe(pub, pub_record, &left);
    FuriPubSubSubscription* b = furi_pubsub_subscribe(pub, pub_record, &right); furi_check(a && b);
    uint32_t first = 0x6DU; furi_pubsub_publish(pub, &first); furi_check(left.count == 1U && right.count == 1U && left.value == first && right.value == first);
    furi_pubsub_unsubscribe(pub, a); uint32_t second = 0x72U; furi_pubsub_publish(pub, &second);
    furi_check(left.count == 1U && right.count == 2U && right.value == second);
    furi_pubsub_unsubscribe(pub, b); furi_pubsub_free(pub);
    return 0;
}
