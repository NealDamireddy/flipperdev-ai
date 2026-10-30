#include <furi.h>
#include <furi/core/mutex.h>

int32_t b001_mtx_03_app(void* p) {
    UNUSED(p);
    FuriMutex* m = furi_mutex_alloc(FuriMutexTypeRecursive);
    furi_check(m != NULL);
    furi_check(furi_mutex_acquire(m, 0U) == FuriStatusOk);
    furi_check(furi_mutex_acquire(m, 0U) == FuriStatusOk);
    furi_check(furi_mutex_release(m) == FuriStatusOk);
    furi_check(furi_mutex_get_owner(m) == furi_thread_get_current_id());
    furi_check(furi_mutex_release(m) == FuriStatusOk);
    furi_check(furi_mutex_get_owner(m) == NULL);
    furi_mutex_free(m);
    return 0;
}
