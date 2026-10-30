#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/path.h>

int32_t b005_train_path_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("\"reports/week 1.csv\"");
    FuriString* relative = furi_string_alloc(); FuriString* output = furi_string_alloc_set_str("stale");
    furi_check(args_read_probably_quoted_string_and_trim(args, relative));
    furi_check(furi_string_empty(args));
    path_concat("/ext/apps/", furi_string_get_cstr(relative), output);
    FuriString* base = furi_string_alloc(); FuriString* ext = furi_string_alloc();
    path_extract_basename(furi_string_get_cstr(output), base); path_extract_ext_str(output, ext);
    furi_check(furi_string_equal_str(output, "/ext/apps/reports/week 1.csv"));
    furi_check(furi_string_equal_str(base, "week 1.csv") && furi_string_equal_str(ext, ".csv"));
    furi_string_free(ext); furi_string_free(base); furi_string_free(output); furi_string_free(relative); furi_string_free(args);
    return 0;
}
