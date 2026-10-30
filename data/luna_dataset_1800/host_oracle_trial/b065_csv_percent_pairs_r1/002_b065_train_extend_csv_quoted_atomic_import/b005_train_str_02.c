#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_str_02_app(void* p) {
    UNUSED(p);
    FuriString* row = furi_string_alloc_set_str("TEMP;42;OK");
    size_t first = furi_string_search_char(row, ';', 0U);
    size_t second = furi_string_search_char(row, ';', first + 1U);
    furi_check(first == 4U && second == 7U);
    FuriString* name = furi_string_alloc(); FuriString* number = furi_string_alloc(); FuriString* status = furi_string_alloc();
    furi_string_set_n(name, row, 0U, first);
    furi_string_set_n(number, row, first + 1U, second - first - 1U);
    furi_string_set_n(status, row, second + 1U, furi_string_size(row) - second - 1U);
    int32_t reading = 0; char* end = NULL;
    furi_check(strint_to_int32(furi_string_get_cstr(number), &end, &reading, 10U) == StrintParseNoError);
    furi_check(*end == '\0' && reading == 42 && furi_string_equal_str(status, "OK"));
    FuriString* summary = furi_string_alloc_printf("%s=%ld/%s", furi_string_get_cstr(name), (long)reading, furi_string_get_cstr(status));
    furi_check(furi_string_equal_str(summary, "TEMP=42/OK"));
    int32_t b005_train_str_02_app(void* p) {
furi_string_free(summary); furi_string_free(status); furi_string_free(number); furi_string_free(name); furi_string_free(row);
    return 0;
}
