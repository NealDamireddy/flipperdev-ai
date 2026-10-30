#include <infrared.h>
#include <core/check.h>
#include <stdbool.h>
#include <stdint.h>

typedef struct { bool level; uint32_t duration; } Timing;
static void append(Timing* out, size_t* count, bool level, uint32_t duration) {
    furi_check(*count < 80U); out[*count] = (Timing){level, duration}; ++*count;
}
static size_t make_nec(Timing* out) {
    static const uint8_t bytes[4] = {0x10U,0xEFU,0x5AU,0xA5U};
    size_t n = 0U; append(out,&n,false,110000U); append(out,&n,true,9000U); append(out,&n,false,4500U);
    for(size_t b=0;b<4U;++b) for(size_t k=0;k<8U;++k) {
        const bool one = ((bytes[b] >> k) & 1U) != 0U; append(out,&n,true,560U); append(out,&n,false,one ? 1690U : 560U);
    }
    append(out,&n,true,560U); append(out,&n,false,110000U); return n;
}
static size_t make_sirc(Timing* out) {
    static const bool bits[12] = {false,true,false,true,false,true,false,true,false,true,false,false};
    size_t n=0U; append(out,&n,false,10000U); append(out,&n,true,2400U); append(out,&n,false,600U);
    for(size_t i=0;i<12U;++i) { append(out,&n,true,bits[i] ? 1200U : 600U); if(i<11U) append(out,&n,false,600U); }
    return n;
}
int32_t b045_test_ir_stream_01_app(void* context) {
    (void)context;
    Timing nec[80], sirc[80]; const size_t nec_count=make_nec(nec), sirc_count=make_sirc(sirc);
    InfraredDecoderHandler* decoder=infrared_alloc_decoder(); furi_check(decoder);
    InfraredMessage first={.protocol=InfraredProtocolUnknown}; bool first_found=false; size_t first_count=0U;
    for(size_t i=0U;i<nec_count;++i) {
        const InfraredMessage* current=infrared_decode(decoder,nec[i].level,nec[i].duration);
        if(current) { first=*current; first_found=true; ++first_count; }
    }
    furi_check(first_found && first_count==1U && first.protocol==InfraredProtocolNEC && first.address==0x10U && first.command==0x5AU && !first.repeat);
    InfraredMessage second={.protocol=InfraredProtocolUnknown}; bool second_found=false; size_t second_count=0U;
    for(size_t i=1U;i<sirc_count;++i) {
        const InfraredMessage* current=infrared_decode(decoder,sirc[i].level,sirc[i].duration);
        if(current) { second=*current; second_found=true; ++second_count; }
    }
    if(!second_found) {
        const InfraredMessage* current=infrared_check_decoder_ready(decoder);
        if(current) { second=*current; second_found=true; ++second_count; }
    }
    furi_check(second_found && second_count==1U && second.protocol==InfraredProtocolSIRC && second.address==5U && second.command==0x2AU && !second.repeat);
    furi_check(first.protocol==InfraredProtocolNEC && first.address==0x10U && first.command==0x5AU && !first.repeat);
    infrared_free_decoder(decoder); return 0;
}
