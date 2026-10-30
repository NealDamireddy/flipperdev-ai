#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/mutex.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_mq_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("EVENT 4294967296");
    FuriString* token = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, token));
    furi_check(args_read_string_and_trim(args, token) && furi_string_empty(args));
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(uint32_t));
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(token), &end, &sequence, 10U) == StrintParseOverflowError);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_check(furi_mutex_get_owner(mutex) == NULL);
    furi_mutex_free(mutex); furi_message_queue_free(queue);
    furi_string_free(token); furi_string_free(args);
    return 0;
}
