#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b005_train_path_01_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str(" /ext/logs/// ");
    path_append(path, "2026/07/");
    path_append(path, "summary.csv");
    FuriString* dir = furi_string_alloc(); FuriString* base = furi_string_alloc(); FuriString* ext = furi_string_alloc();
    path_extract_dirname(furi_string_get_cstr(path), dir);
    path_extract_basename(furi_string_get_cstr(path), base);
    path_extract_ext_str(path, ext);
    furi_check(furi_string_equal_str(path, "/ext/logs/2026/07/summary.csv"));
    furi_check(furi_string_equal_str(dir, "/ext/logs/2026/07"));
    furi_check(furi_string_equal_str(base, "summary.csv"));
    furi_check(furi_string_equal_str(ext, ".csv"));
    furi_string_free(ext); furi_string_free(base); furi_string_free(dir); furi_string_free(path);
    return 0;
}
