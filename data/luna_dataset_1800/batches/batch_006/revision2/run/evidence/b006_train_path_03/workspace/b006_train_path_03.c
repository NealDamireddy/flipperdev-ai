#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b006_train_path_03_app(void* context) {
    UNUSED(context);
FuriString* p=furi_string_alloc_set_str("/ext/logs"); FuriString* dir=furi_string_alloc(); FuriString* stem=furi_string_alloc();
    path_append(p,"daily"); path_append(p,"run-01.txt"); furi_check(furi_string_equal_str(p,"/ext/logs/daily/run-01.txt"));
    path_extract_dirname(furi_string_get_cstr(p),dir); path_extract_filename_no_ext(furi_string_get_cstr(p),stem);
    furi_check(furi_string_equal_str(dir,"/ext/logs/daily") && furi_string_equal_str(stem,"run-01"));
    furi_string_free(stem); furi_string_free(dir); furi_string_free(p);
    return 0;
}
