#include <furi.h>
#include <furi/core/string.h>

int32_t b026_train_str_02_app(void* p) {
    UNUSED(p);
    FuriString* display = furi_string_alloc_printf("Probe %u: %d", 2U, -5);
    furi_string_utf8_push(display, 0x00B0U);
    furi_string_cat_str(display, "C");
    furi_check(furi_string_equal_str(display, "Probe 2: -5°C"));
    furi_check(furi_string_utf8_length(display) == 13U);
    furi_check(furi_string_size(display) == 14U);
    furi_string_free(display);
    return 0;
}
