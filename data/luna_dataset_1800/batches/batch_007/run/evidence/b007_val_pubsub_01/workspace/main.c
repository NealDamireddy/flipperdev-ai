#include <furi.h>
#include <furi/core/pubsub.h>

typedef struct { uint32_t count; uint32_t value; } PubLog;
static void pub_record(const void* message, void* context) { PubLog* log = context; log->count++; log->value = *(const uint32_t*)message; }
static void pub_add(const void* message, void* context) { *(uint32_t*)context += *(const uint32_t*)message; }
static void pub_xor(const void* message, void* context) { *(uint32_t*)context ^= *(const uint32_t*)message; }
int32_t b007_val_pubsub_01_main(void* context) {
    UNUSED(context);
    FuriPubSub* pub = furi_pubsub_alloc(); furi_check(pub);
    uint32_t sum = 0U, xor_value = 0U;
    FuriPubSubSubscription* a = furi_pubsub_subscribe(pub, pub_add, &sum);
    FuriPubSubSubscription* b = furi_pubsub_subscribe(pub, pub_xor, &xor_value); furi_check(a && b);
    uint32_t m1 = 0x35U, m2 = 0x0FU; furi_pubsub_publish(pub, &m1); furi_pubsub_publish(pub, &m2);
    furi_check(sum == 0x44U && xor_value == (0x35U ^ 0x0FU));
    furi_pubsub_unsubscribe(pub, b); furi_pubsub_unsubscribe(pub, a); furi_pubsub_free(pub);
    return 0;
}
