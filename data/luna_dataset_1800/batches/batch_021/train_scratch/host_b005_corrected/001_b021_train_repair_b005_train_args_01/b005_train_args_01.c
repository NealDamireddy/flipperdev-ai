#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/path.h>

int32_t b005_train_args_01_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("\"/ext/daily logs/run.csv\" 250ms");
    FuriString* path = furi_string_alloc();
    FuriString* ext = furi_string_alloc();
    uint32_t delay_ms = 0U;
    FuriString* duration_text = furi_string_alloc();
    furi_check(args_read_probably_quoted_string_and_trim(args, path));
    furi_check(path_contains_only_ascii(furi_string_get_cstr(path)));
    path_extract_ext_str(path, ext);
    furi_check(furi_string_equal_str(ext, ".csv"));
    furi_check(args_read_string_and_trim(args, duration_text));
    furi_check(furi_string_empty(args));
    furi_check(args_read_duration(duration_text, &delay_ms, NULL));
    furi_check(delay_ms == 250U);
    furi_string_free(duration_text); furi_string_free(ext); furi_string_free(path); furi_string_free(args);
    return 0;
}
