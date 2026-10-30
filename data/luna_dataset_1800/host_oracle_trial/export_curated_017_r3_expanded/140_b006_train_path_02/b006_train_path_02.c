#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b006_train_path_02_app(void* context) {
    UNUSED(context);
FuriString* file=furi_string_alloc_set_str("/ext/archive/data.bin"); FuriString* dir=furi_string_alloc_set_str("/ext/archive/"); FuriString* ext=furi_string_alloc();
    bool file_ok=path_contains_only_ascii(furi_string_get_cstr(file)); path_extract_ext_str(file,ext); file_ok=file_ok && furi_string_equal_str(ext,".bin");
    path_extract_ext_str(dir,ext); bool dir_ok=!furi_string_empty(ext); furi_check(file_ok && !dir_ok);
    furi_string_free(ext); furi_string_free(dir); furi_string_free(file);
    return 0;
}
