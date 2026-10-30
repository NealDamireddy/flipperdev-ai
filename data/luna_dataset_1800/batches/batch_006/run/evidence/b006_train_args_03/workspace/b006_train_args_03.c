#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b006_train_args_03_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("WRITE 03 A10F22"); FuriString* w=furi_string_alloc(); uint8_t b[3]={0U};
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"WRITE"));
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"03"));
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args));
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(w),b)); furi_check(b[0]==0xA1U && b[1]==0x0FU && b[2]==0x22U);
    furi_string_free(w); furi_string_free(args);
    return 0;
}
