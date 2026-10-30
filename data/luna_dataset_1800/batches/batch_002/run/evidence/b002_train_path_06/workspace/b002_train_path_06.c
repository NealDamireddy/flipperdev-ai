#include <furi.h>
#include #include <lib/toolbox/path.h>

int32_t b002_train_path_06_app(void* p) {
    UNUSED(p);
    FuriString* out = furi_string_alloc_set_str("stale");
    path_concat("/apps/", " report.txt ", out);
    furi_check(furi_string_equal_str(out, "/apps/report.txt"));
    furi_string_free(out);
    return 0;
}
