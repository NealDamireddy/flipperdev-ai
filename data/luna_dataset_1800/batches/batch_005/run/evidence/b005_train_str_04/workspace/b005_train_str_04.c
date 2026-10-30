#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b005_train_str_04_app(void* p) {
    UNUSED(p);
    FuriString* summary = furi_string_alloc_printf("ERR:%u:%s", 7U, "timeout");
    const char* bytes = furi_string_get_cstr(summary);
    size_t length = furi_string_size(summary);
    uint32_t crc = crc32_calc_buffer(0U, bytes, length);
    furi_check(length == strlen("ERR:7:timeout"));
    furi_check(crc == crc32_calc_buffer(0U, bytes, strlen(bytes)));
    furi_check(crc != crc32_calc_buffer(0U, bytes, length + 1U));
    furi_string_free(summary);
    return 0;
}
