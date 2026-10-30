#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_02_app(void* p) {
    UNUSED(p);
    FuriString* command = furi_string_alloc_set_str("ReSeT");
    furi_check(furi_string_cmpi_str(command, "reset") == 0);
    furi_string_free(command);
    return 0;
}
