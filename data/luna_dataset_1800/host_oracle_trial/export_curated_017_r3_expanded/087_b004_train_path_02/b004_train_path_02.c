#include <furi.h>
#include <lib/toolbox/path.h>

int32_t b004_train_path_02_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("/data/archive.long");
    char ext[5] = {0};
    path_extract_extension(path, ext, sizeof(ext));
    furi_check(strcmp(ext, ".lon") == 0);
    furi_string_free(path);
    return 0;
}
