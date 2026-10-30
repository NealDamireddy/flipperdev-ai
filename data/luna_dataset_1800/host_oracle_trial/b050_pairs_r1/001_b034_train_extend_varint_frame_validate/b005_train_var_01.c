#include <furi.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/hex.h>
#include <lib/toolbox/varint.h>
#include <string.h>


#include <string.h>
static bool decode_frame(const uint8_t* frame,size_t frame_size,uint8_t* output,size_t capacity,size_t* output_size) {
    if(!frame || !output || !output_size || frame_size<5U) return false;
    size_t prefix=0U; bool terminated=false;
    for(size_t i=0U;i<5U && i<frame_size;i++) {
        uint8_t byte=frame[i];
        if(i==4U && (byte&0xF0U)) return false;
        if((byte&0x80U)==0U) { prefix=i+1U; terminated=true; break; }
    }
    if(!terminated || (prefix>1U && (frame[prefix-1U]&0x7FU)==0U)) return false;
    uint32_t payload_size=0U;
    if(varint_uint32_unpack(&payload_size,frame,prefix)!=prefix || payload_size>capacity) return false;
    if(prefix+(size_t)payload_size+4U!=frame_size) return false;
    const size_t crc_at=prefix+(size_t)payload_size;
    uint32_t expected=(uint32_t)frame[crc_at] | ((uint32_t)frame[crc_at+1U]<<8) |
                      ((uint32_t)frame[crc_at+2U]<<16) | ((uint32_t)frame[crc_at+3U]<<24);
    if(crc32_calc_buffer(0U,frame,crc_at)!=expected) return false;
    memcpy(output,frame+prefix,payload_size); *output_size=payload_size; return true;
}
static void append_crc(uint8_t* frame,size_t prefix,size_t payload_size) {
    uint32_t crc=crc32_calc_buffer(0U,frame,prefix+payload_size); size_t at=prefix+payload_size;
    frame[at]=(uint8_t)crc; frame[at+1U]=(uint8_t)(crc>>8); frame[at+2U]=(uint8_t)(crc>>16); frame[at+3U]=(uint8_t)(crc>>24);
}
static void preserve_decode_failure(const uint8_t* frame,size_t size,uint8_t* output,size_t capacity) {
    size_t output_size=777U; output[0]=0x5AU;
    furi_check(!decode_frame(frame,size,output,capacity,&output_size));
    furi_check(output_size==777U && output[0]==0x5AU);
}

int32_t b005_train_var_01_app(void* p) {
    UNUSED(p);
    FuriString* text = furi_string_alloc_set_str("A1B2C3");
    uint8_t payload[3] = {0U};
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(text), payload));
    uint8_t frame[8] = {0U};
    size_t prefix = varint_uint32_pack(3U, frame);
    memcpy(frame + prefix, payload, sizeof(payload));
    uint32_t full = crc32_calc_buffer(0U, frame, prefix + sizeof(payload));
    uint32_t chained = crc32_calc_buffer(0U, frame, prefix);
    chained = crc32_calc_buffer(chained, payload, sizeof(payload));
    furi_check(full == chained && prefix == 1U && frame[0] == 3U);

    furi_check(full==0x3FD51895U);
    uint8_t payload130[130]; for(size_t i=0U;i<sizeof(payload130);i++) payload130[i]=(uint8_t)(i*37U+11U);
    uint8_t long_frame[136]={0U}; size_t long_prefix=varint_uint32_pack(130U,long_frame);
    furi_check(long_prefix==2U && long_frame[0]==0x82U && long_frame[1]==0x01U);
    memcpy(long_frame+long_prefix,payload130,sizeof(payload130)); append_crc(long_frame,long_prefix,sizeof(payload130));
    const size_t long_size=long_prefix+sizeof(payload130)+4U;
    uint8_t decoded[130]={0U}; size_t decoded_size=999U;
    furi_check(decode_frame(long_frame,long_size,decoded,sizeof(decoded),&decoded_size));
    furi_check(decoded_size==sizeof(payload130) && memcmp(decoded,payload130,sizeof(payload130))==0);
    const uint8_t truncated_prefix[]={0x82U}; preserve_decode_failure(truncated_prefix,sizeof(truncated_prefix),decoded,sizeof(decoded));
    preserve_decode_failure(long_frame,long_size-1U,decoded,sizeof(decoded));
    long_frame[long_size-1U]^=1U; preserve_decode_failure(long_frame,long_size,decoded,sizeof(decoded)); long_frame[long_size-1U]^=1U;
    uint8_t trailing[137]; memcpy(trailing,long_frame,long_size); trailing[long_size]=0U;
    preserve_decode_failure(trailing,long_size+1U,decoded,sizeof(decoded));
    const uint8_t bad_width[]={0x80U,0x80U,0x80U,0x80U,0x10U}; preserve_decode_failure(bad_width,sizeof(bad_width),decoded,sizeof(decoded));
    uint8_t over_capacity[5]; size_t over_prefix=varint_uint32_pack(131U,over_capacity);
    preserve_decode_failure(over_capacity,over_prefix,decoded,sizeof(decoded));
    uint32_t decoded_length = 0U;
    furi_check(varint_uint32_unpack(&decoded_length, frame, prefix) == prefix);
    furi_check(decoded_length == sizeof(payload));
    furi_string_free(text);
    return 0;
}
