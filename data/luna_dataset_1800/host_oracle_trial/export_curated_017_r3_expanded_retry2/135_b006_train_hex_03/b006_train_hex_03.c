#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b006_train_hex_03_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("AA 1G"); FuriString* w=furi_string_alloc(); uint8_t first[1]={0U},second[1]={0U}; bool accepted=false;
    furi_check(args_read_string_and_trim(args,w) && hex_chars_to_uint8(furi_string_get_cstr(w),first) && first[0]==0xAAU);
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args)); accepted=hex_chars_to_uint8(furi_string_get_cstr(w),second);
    furi_check(!accepted && first[0]==0xAAU); furi_string_free(w); furi_string_free(args);
    return 0;
}
