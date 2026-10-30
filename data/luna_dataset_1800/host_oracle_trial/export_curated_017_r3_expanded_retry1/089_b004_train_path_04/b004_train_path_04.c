#include <furi.h>
#include <lib/toolbox/path.h>

int32_t b004_train_path_04_app(void* p) {
    UNUSED(p);
    furi_check(path_contains_only_ascii("/apps/notes.txt"));
    return 0;
}
