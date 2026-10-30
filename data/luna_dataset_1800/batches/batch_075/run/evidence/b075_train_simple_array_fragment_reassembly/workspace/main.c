#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>
typedef struct { SimpleArray* bytes; uint8_t present; } Reassembly;
typedef struct { uint8_t offset; uint8_t length; const uint8_t* data; } Fragment;
static bool apply_fragment(Reassembly* state,const Fragment* fragment) {
    if(!state || !state->bytes || !fragment || !fragment->data || fragment->length==0U || simple_array_get_count(state->bytes)!=6U) { return false; }
    if((uint16_t)fragment->offset+(uint16_t)fragment->length>6U) { return false; }
    uint8_t staged[6];
    uint8_t mask=state->present;
    for(uint8_t i=0U;i<6U;i++) {
        staged[i]=*(const uint8_t*)simple_array_cget(state->bytes,i);
    }
    for(uint8_t i=0U;i<fragment->length;i++) {
        uint8_t position=(uint8_t)(fragment->offset+i);
        uint8_t bit=(uint8_t)(1U<<position);
        if((mask&bit)!=0U && staged[position]!=fragment->data[i]) { return false; }
        staged[position]=fragment->data[i];
        mask=(uint8_t)(mask|bit);
    }
    for(uint8_t i=0U;i<6U;i++) {
        *(uint8_t*)simple_array_get(state->bytes,i)=staged[i];
    }
    state->present=mask;
    return true;
}
static bool reassembly_complete(const Reassembly* state) { return state && state->present==0x3FU; }
int32_t b075_fragment_reassembly_app(void* p) {
    UNUSED(p);
    SimpleArray* bytes=simple_array_alloc(&simple_array_config_uint8_t);
    simple_array_init(bytes,6U);
    Reassembly state={.bytes=bytes,.present=0U};
    const uint8_t tail[]={0xFFU,0x41U,0x00U};
    const uint8_t middle[]={0x00U,0x17U};
    const uint8_t head[]={0xD2U};
    Fragment f_tail={.offset=3U,.length=3U,.data=tail};
    Fragment f_middle={.offset=1U,.length=2U,.data=middle};
    Fragment f_head={.offset=0U,.length=1U,.data=head};
    furi_check(apply_fragment(&state,&f_tail) && !reassembly_complete(&state));
    furi_check(apply_fragment(&state,&f_middle) && !reassembly_complete(&state));
    furi_check(apply_fragment(&state,&f_middle));
    const uint8_t conflict[]={0x00U,0x18U};
    Fragment f_conflict={.offset=1U,.length=2U,.data=conflict};
    uint8_t prior_mask=state.present;
    uint8_t before_conflict[6];
    for(uint8_t i=0U;i<6U;i++) {
        before_conflict[i]=*(const uint8_t*)simple_array_cget(bytes,i);
    }
    furi_check(!apply_fragment(&state,&f_conflict) && state.present==prior_mask);
    for(uint8_t i=0U;i<6U;i++) {
        furi_check(*(const uint8_t*)simple_array_cget(bytes,i)==before_conflict[i]);
    }
    furi_check(apply_fragment(&state,&f_head) && reassembly_complete(&state));
    const uint8_t expected[]={0xD2U,0x00U,0x17U,0xFFU,0x41U,0x00U};
    for(uint8_t i=0U;i<6U;i++) {
        furi_check(*(const uint8_t*)simple_array_cget(bytes,i)==expected[i]);
    }
    const uint8_t bad[]={0xAAU,0xBBU};
    Fragment f_outside={.offset=5U,.length=2U,.data=bad};
    prior_mask=state.present;
    furi_check(!apply_fragment(&state,&f_outside) && state.present==prior_mask);
    simple_array_free(bytes);
    return 0;
}
