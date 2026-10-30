#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_01_app(void* p) {
    UNUSED(p);
    FuriString* command = furi_string_alloc_set_str("READ:STATUS");
    furi_check(furi_string_start_with_str(command, "READ:"));
    furi_check(!furi_string_start_with_str(command, "read:"));
    furi_string_free(command);
    return 0;
}
