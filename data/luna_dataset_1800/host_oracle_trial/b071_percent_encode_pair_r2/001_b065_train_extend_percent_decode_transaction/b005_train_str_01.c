#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/str_buffer.h>


static int hex_nibble_ascii(char ch) {
    if(ch>='0' && ch<='9') { return ch-'0'; }
    if(ch>='a' && ch<='f') { return ch-'a'+10; }
    if(ch>='A' && ch<='F') { return ch-'A'+10; }
    return -1;
}
static bool decode_percent_text(const char* input,FuriString* output,size_t* error_offset) {
    if(!input || !output || !error_offset) { return false; }
    char staged[64];
    size_t length=0U;
    size_t input_len=strlen(input);
    for(size_t pos=0U;pos<input_len;pos++) {
        unsigned char byte=(unsigned char)input[pos];
        if(input[pos]=='%') {
            if(pos+2U>=input_len) { *error_offset=pos; return false; }
            int hi=hex_nibble_ascii(input[pos+1U]);
            int lo=hex_nibble_ascii(input[pos+2U]);
            if(hi<0 || lo<0) { *error_offset=pos; return false; }
            byte=(unsigned char)((unsigned int)hi*16U+(unsigned int)lo);
            if(byte==0U) { *error_offset=pos; return false; }
            pos+=2U;
        }
        if(length>=sizeof(staged)-1U) { *error_offset=pos; return false; }
        staged[length++]=(char)byte;
    }
    staged[length]='\0';
    furi_string_set_str(output,staged);
    *error_offset=input_len;
    return true;
}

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

    FuriString* decoded=furi_string_alloc_set_str("prior");
    size_t decode_offset=0U;
    furi_check(decode_percent_text("name%3Dflipper%20zero+ok",decoded,&decode_offset));
    furi_check(furi_string_equal_str(decoded,"name=flipper zero+ok"));
    const char* invalid_encoded[]={"abc%","abc%A","abc%2G","abc%00","abc%20%00"};
    for(size_t i=0U;i<sizeof(invalid_encoded)/sizeof(invalid_encoded[0]);i++) {
        furi_string_set_str(decoded,"stable");
        furi_check(!decode_percent_text(invalid_encoded[i],decoded,&decode_offset));
        furi_check(furi_string_equal_str(decoded,"stable"));
    }
    char exact_capacity[64];
    memset(exact_capacity,'x',63U);
    exact_capacity[63]='\0';
    furi_check(decode_percent_text(exact_capacity,decoded,&decode_offset));
    furi_check(furi_string_size(decoded)==63U);
    char too_long[65];
    memset(too_long,'y',64U);
    too_long[64]='\0';
    furi_string_set_str(decoded,"stable-long");
    furi_check(!decode_percent_text(too_long,decoded,&decode_offset));
    furi_check(furi_string_equal_str(decoded,"stable-long"));
    furi_string_free(decoded);

    str_buffer_clear_all_clones(&snapshots);
    furi_string_free(log);
    return 0;
}
