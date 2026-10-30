/* Executes pinned FlipperFormat/Stream/StringStream implementation entry points. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <furi/core/string.h>
#include <flipper_format.h>

int main(void) {
    FlipperFormat* format = flipper_format_string_alloc();
    uint32_t count = 999U;
    assert(flipper_format_write_string_cstr(format, "Record", "alpha"));
    assert(flipper_format_tell(format) > 0U);
    int at_eof = flipper_format_get_value_count(format, "Record", &count);
    printf("after_write_eof tell=%zu count_ok=%d count=%u\n", flipper_format_tell(format), at_eof, count);
    assert(!at_eof);
    assert(flipper_format_rewind(format));
    count = 999U;
    int after_rewind = flipper_format_get_value_count(format, "Record", &count);
    printf("after_rewind tell=%zu count_ok=%d count=%u\n", flipper_format_tell(format), after_rewind, count);
    assert(after_rewind && count == 1U);
    flipper_format_free(format);
    puts("PASS: EOF lookup fails; rewind restores successful value count.");
    return 0;
}
