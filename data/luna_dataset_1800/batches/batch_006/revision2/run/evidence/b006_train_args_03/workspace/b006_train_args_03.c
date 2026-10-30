#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b006_train_args_03_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("WRITE 03 A10F22"); FuriString* w=furi_string_alloc(); uint8_t b[3]={0U};
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"WRITE"));
    int byte_count=0;
    furi_check(args_read_int_and_trim(args,&byte_count) && byte_count==3);
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args));
    size_t expected_width=(size_t)byte_count*2U;
    bool exact_width=furi_string_size(w)==expected_width;
    if(exact_width) furi_check(hex_chars_to_uint8(furi_string_get_cstr(w),b));
    furi_check(exact_width && b[0]==0xA1U && b[1]==0x0FU && b[2]==0x22U);
    FuriString* short_payload=furi_string_alloc_set_str("A10F");
    bool short_accepted=false;
    if(furi_string_size(short_payload)==expected_width) short_accepted=hex_chars_to_uint8(furi_string_get_cstr(short_payload),b);
    furi_check(!short_accepted);
    furi_string_free(short_payload);
    furi_string_free(w); furi_string_free(args);
    return 0;
}
