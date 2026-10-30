#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_03_app(void* p) {
    UNUSED(p);
    FuriString* base = furi_string_alloc();
    path_extract_basename("  /data/archive///  ", base);
    furi_check(furi_string_equal_str(base, "archive"));
    furi_string_free(base);
    return 0;
}
