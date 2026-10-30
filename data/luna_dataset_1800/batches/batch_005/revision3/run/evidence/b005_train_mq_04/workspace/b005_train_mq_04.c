#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/mutex.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_mq_04_app(void* p) {
    UNUSED(p);
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(uint8_t));
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    uint8_t first = 4U;
    furi_check(furi_mutex_acquire(mutex, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &first, 0U) == FuriStatusOk);
    const char malformed[] = "2x"; char* end = NULL; uint32_t second = 0U;
    furi_check(strint_to_uint32(malformed, &end, &second, 10U) == StrintParseNoError);
    furi_check(*end == 'x');
    furi_check(furi_message_queue_reset(queue) == FuriStatusOk);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_check(furi_message_queue_get_space(queue) == 2U);
    furi_mutex_free(mutex); furi_message_queue_free(queue);
    return 0;
}
