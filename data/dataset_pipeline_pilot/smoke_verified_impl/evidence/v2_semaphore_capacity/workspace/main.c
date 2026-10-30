#include <furi.h>

int32_t semaphore_capacity_main(void* context) {
    UNUSED(context);
    FuriSemaphore* semaphore = furi_semaphore_alloc(2U, 1U);
    furi_check(semaphore);
    furi_check(furi_semaphore_get_count(semaphore) == 1U);
    furi_check(furi_semaphore_acquire(semaphore, 0U) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(semaphore) == 0U);
    furi_check(furi_semaphore_acquire(semaphore, 0U) == FuriStatusErrorResource);
    furi_check(furi_semaphore_release(semaphore) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(semaphore) == 1U);
    furi_check(furi_semaphore_release(semaphore) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(semaphore) == 2U);
    furi_check(furi_semaphore_release(semaphore) == FuriStatusErrorResource);
    furi_check(furi_semaphore_get_count(semaphore) == 2U);
    furi_semaphore_free(semaphore);
    return 0;
}
