#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b006_train_hex_01_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("D1 1020 7A"); FuriString* w=furi_string_alloc(); uint8_t payload[2]={0U},tail[1]={0U};
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"D1"));
    furi_check(args_read_string_and_trim(args,w) && hex_chars_to_uint8(furi_string_get_cstr(w),payload));
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args) && hex_chars_to_uint8(furi_string_get_cstr(w),tail));
    furi_check(payload[0]==0x10U && payload[1]==0x20U && tail[0]==0x7AU); furi_string_free(w); furi_string_free(args);
    return 0;
}
