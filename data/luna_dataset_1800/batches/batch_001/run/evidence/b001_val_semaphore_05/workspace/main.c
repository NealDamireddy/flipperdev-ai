#include <furi.h>

int32_t b001_val_semaphore_05_main(void* context) {
    UNUSED(context);
    FuriSemaphore* s=furi_semaphore_alloc(2U,0U); furi_check(s); furi_check(furi_semaphore_acquire(s,0U)==FuriStatusErrorResource); furi_check(furi_semaphore_get_count(s)==0U); furi_check(furi_semaphore_get_space(s)==2U); furi_check(furi_semaphore_release(s)==FuriStatusOk); furi_check(furi_semaphore_acquire(s,0U)==FuriStatusOk); furi_check(furi_semaphore_get_count(s)==0U); furi_semaphore_free(s);
    return 0;
}
