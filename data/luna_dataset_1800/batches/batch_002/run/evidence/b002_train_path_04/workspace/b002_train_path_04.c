#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_04_app(void* p) {
    UNUSED(p);
    FuriString* dir = furi_string_alloc();
    path_extract_dirname("/data/logs/session///", dir);
    furi_check(furi_string_equal_str(dir, "/data/logs"));
    furi_string_free(dir);
    return 0;
}
