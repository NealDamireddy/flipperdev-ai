#include <furi.h>
#include <lib/toolbox/path.h>

int32_t b004_train_path_03_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("/data/README");
    FuriString* ext = furi_string_alloc_set_str(".old");
    path_extract_ext_str(path, ext);
    furi_check(furi_string_empty(ext));
    furi_string_free(ext); furi_string_free(path);
    return 0;
}
