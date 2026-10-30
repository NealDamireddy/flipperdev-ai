#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_05_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str(" /data/// ");
    path_append(path, " /exports/ ");
    furi_check(furi_string_equal_str(path, "/data/exports"));
    furi_string_free(path);
    return 0;
}
