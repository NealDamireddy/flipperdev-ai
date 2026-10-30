#include <furi.h>
#include <furi/core/mutex.h>

int32_t b001_mtx_02_app(void* p) {
    UNUSED(p);
    FuriMutex* m = furi_mutex_alloc(FuriMutexTypeNormal);
    furi_check(m != NULL);
    furi_check(furi_mutex_acquire(m, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_mutex_acquire(m, 0U) == FuriStatusErrorResource);
    furi_check(furi_mutex_release(m) == FuriStatusOk);
    furi_mutex_free(m);
    return 0;
}
