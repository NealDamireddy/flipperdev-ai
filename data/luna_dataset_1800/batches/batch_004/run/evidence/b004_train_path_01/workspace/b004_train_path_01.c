#include <furi.h>
#include <lib/toolbox/path.h>

int32_t b004_train_path_01_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("/backup/snapshot.tar");
    FuriString* name = furi_string_alloc();
    path_extract_filename(path, name, false);
    furi_check(furi_string_equal_str(name, "snapshot.tar"));
    path_extract_filename(path, name, true);
    furi_check(furi_string_equal_str(name, "snapshot"));
    furi_string_free(name); furi_string_free(path);
    return 0;
}
