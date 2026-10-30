#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_01_app(void* p) {
    UNUSED(p);
    FuriString* name = furi_string_alloc();
    path_extract_filename_no_ext("/logs/2026/record.bin", name);
    furi_check(furi_string_equal_str(name, "record"));
    furi_string_free(name);
    return 0;
}
