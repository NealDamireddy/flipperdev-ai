#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/str_buffer.h>

int32_t b005_train_str_01_app(void* p) {
    UNUSED(p);
    StrBuffer snapshots = {0};
    FuriString* log = furi_string_alloc_set_str("BOOT");
    const char* initial = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%s", "READY");
    const char* ready = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%u", 2U);
    furi_check(strcmp(initial, "BOOT") == 0);
    furi_check(strcmp(ready, "BOOT:READY") == 0);
    furi_check(furi_string_equal_str(log, "BOOT:READY:2"));
    uint32_t crc = crc32_calc_buffer(0U, furi_string_get_cstr(log), furi_string_size(log));
    furi_check(crc != 0U && snapshots.n_owned_strings == 2U);
    str_buffer_clear_all_clones(&snapshots);
    furi_string_free(log);
int32_t b005_train_str_01_app(void* p) {
    return 0;
}
