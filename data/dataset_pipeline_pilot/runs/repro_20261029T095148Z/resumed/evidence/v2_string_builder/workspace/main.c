#include <furi.h>

int32_t status_string_main(void* context) {
    UNUSED(context);
    FuriString* status = furi_string_alloc();
    furi_check(status);
    furi_string_cat_str(status, "MODE:");
    furi_string_cat_str(status, "READY");
    furi_check(furi_string_size(status) == 10U);
    furi_check(strcmp(furi_string_get_cstr(status), "MODE:READY") == 0);
    furi_string_reset(status);
    furi_check(furi_string_size(status) == 0U);
    furi_check(furi_string_get_cstr(status)[0] == '\0');
    furi_string_free(status);
    return 0;
}
