#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/pretty_format.h>
#include <string.h>
int32_t b032_train_pretty_truncation_cap_app(void* p) {
    UNUSED(p);
    uint8_t bytes[257] = {0}; bytes[255] = 0x3CU; bytes[256] = 0xA7U;
    FuriString* out = furi_string_alloc();
    pretty_format_bytes_hex_canonical(out, 16U, NULL, bytes, 256U);
    const char* exact = furi_string_get_cstr(out);
    furi_check(strstr(exact, "Data is too big") == NULL);
    size_t bars = 0U, zero_cells = 0U, final_cell = 0U;
    const char* scan = exact;
    while((scan = strchr(scan, '|')) != NULL) { bars++; scan++; }
    scan = exact;
    while((scan = strstr(scan, "00 ")) != NULL) { zero_cells++; scan += 3U; }
    scan = exact;
    while((scan = strstr(scan, "3C ")) != NULL) { final_cell++; scan += 3U; }
    furi_check(bars == 16U && zero_cells == 255U && final_cell == 1U);
    furi_string_reset(out);
    pretty_format_bytes_hex_canonical(out, 16U, NULL, bytes, sizeof(bytes));
    furi_check(strstr(furi_string_get_cstr(out), "Data is too big. Showing only the first 256 bytes.") != NULL);
    furi_check(strstr(furi_string_get_cstr(out), "A7") == NULL);
    size_t emitted = 0U; scan = furi_string_get_cstr(out);
    while((scan = strstr(scan, "00 ")) != NULL) { emitted++; scan += 3U; }
    scan = furi_string_get_cstr(out);
    while((scan = strstr(scan, "3C ")) != NULL) { emitted++; scan += 3U; }
    furi_check(emitted == 256U);
    furi_string_free(out);
    return 0;
}
