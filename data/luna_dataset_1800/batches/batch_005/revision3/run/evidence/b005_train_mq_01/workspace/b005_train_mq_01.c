#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/mutex.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_mq_01_app(void* p) {
    UNUSED(p);
    typedef struct { uint8_t command; uint32_t sequence; } Event;
    FuriString* args = furi_string_alloc_set_str("CAPTURE 77");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, word) && furi_string_equal_str(word, "CAPTURE"));
    furi_check(args_read_string_and_trim(args, word) && furi_string_empty(args));
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(word), &end, &sequence, 10U) == StrintParseNoError);
    furi_check(*end == '\0' && sequence == 77U);
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(Event));
    Event send = {.command = 3U, .sequence = sequence}, receive = {0};
    furi_check(furi_mutex_acquire(mutex, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_mutex_get_owner(mutex) == furi_thread_get_current_id());
    furi_check(furi_message_queue_put(queue, &send, 0U) == FuriStatusOk);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, &receive, 0U) == FuriStatusOk);
    furi_check(receive.command == 3U && receive.sequence == 77U);
    furi_message_queue_free(queue); furi_mutex_free(mutex);
    furi_string_free(word); furi_string_free(args);
    return 0;
}
