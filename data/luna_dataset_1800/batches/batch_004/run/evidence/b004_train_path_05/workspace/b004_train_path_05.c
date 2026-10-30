#include <furi.h>
#include <lib/toolbox/path.h>

int32_t b004_train_path_05_app(void* p) {
    UNUSED(p);
    FuriString* dir = furi_string_alloc_set_str("stale");
    path_extract_dirname("/readme.txt", dir);
    furi_check(furi_string_empty(dir));
    furi_string_free(dir);
    return 0;
}
