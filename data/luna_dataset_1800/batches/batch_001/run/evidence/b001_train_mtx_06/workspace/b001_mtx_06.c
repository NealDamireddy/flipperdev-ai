#include <furi.h>
#include <furi/core/mutex.h>

int32_t b001_mtx_06_app(void* p) {
    UNUSED(p);
    FuriMutex* normal = furi_mutex_alloc(FuriMutexTypeNormal);
    FuriMutex* recursive = furi_mutex_alloc(FuriMutexTypeRecursive);
    furi_check(normal != NULL && recursive != NULL);
    furi_check(furi_mutex_acquire(normal, 0U) == FuriStatusOk);
    furi_check(furi_mutex_acquire(recursive, 0U) == FuriStatusOk);
    furi_check(furi_mutex_acquire(normal, 0U) == FuriStatusErrorResource);
    furi_check(furi_mutex_acquire(recursive, 0U) == FuriStatusOk);
    furi_check(furi_mutex_release(recursive) == FuriStatusOk);
    furi_check(furi_mutex_release(recursive) == FuriStatusOk);
    furi_check(furi_mutex_release(normal) == FuriStatusOk);
    furi_mutex_free(normal); furi_mutex_free(recursive);
    return 0;
}
