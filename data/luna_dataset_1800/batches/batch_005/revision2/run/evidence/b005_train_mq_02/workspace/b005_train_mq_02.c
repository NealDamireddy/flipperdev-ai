#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/mutex.h>

int32_t b005_train_mq_02_app(void* p) {
    UNUSED(p);
    typedef struct { uint16_t kind; uint16_t id; } Event;
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(Event));
    Event a = {.kind = 1U, .id = 10U}, b = {.kind = 2U, .id = 20U};
    Event c = {.kind = 3U, .id = 30U}, got = {0};
    furi_check(furi_mutex_acquire(mutex, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &a, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &b, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &c, 0U) == FuriStatusErrorResource);
    furi_check(furi_message_queue_get_count(queue) == 2U);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, &got, 0U) == FuriStatusOk && got.id == 10U);
    furi_check(furi_message_queue_get(queue, &got, 0U) == FuriStatusOk && got.id == 20U);
    furi_message_queue_free(queue); furi_mutex_free(mutex);
    return 0;
}
