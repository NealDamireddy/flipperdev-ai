#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b005_train_path_02_app(void* p) {
    UNUSED(p);
    const char* candidates[] = {"/ext/notes/a.txt", "/ext/notes/b.bin", "/ext/notes/bad?.txt"};
    size_t accepted = 0U;
    for(size_t i = 0U; i < sizeof(candidates) / sizeof(candidates[0]); ++i) {
        FuriString* path = furi_string_alloc_set_str(candidates[i]);
        FuriString* ext = furi_string_alloc();
        path_extract_ext_str(path, ext);
        if(path_contains_only_ascii(candidates[i]) && furi_string_equal_str(ext, ".txt")) accepted++;
        furi_string_free(ext); furi_string_free(path);
    }
    furi_check(accepted == 1U);
    return 0;
}
