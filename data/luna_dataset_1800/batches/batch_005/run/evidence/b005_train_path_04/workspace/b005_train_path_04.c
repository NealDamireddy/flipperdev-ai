#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b005_train_path_04_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("/data.v2/export/backup.tar");
    FuriString* ext = furi_string_alloc(); FuriString* base = furi_string_alloc();
    path_extract_ext_str(path, ext); path_extract_basename(furi_string_get_cstr(path), base);
    furi_check(furi_string_equal_str(ext, ".tar"));
    furi_check(furi_string_equal_str(base, "backup.tar"));
    furi_string_free(base); furi_string_free(ext); furi_string_free(path);
    return 0;
}
