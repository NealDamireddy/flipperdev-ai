#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_02_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("/cache/image.raw");
    FuriString* ext = furi_string_alloc();
    path_extract_ext_str(path, ext);
    furi_check(furi_string_equal_str(ext, ".raw"));
    furi_string_free(ext); furi_string_free(path);
    return 0;
}
