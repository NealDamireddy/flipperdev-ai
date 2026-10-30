#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>


static bool median_twice_u8(const SimpleArray* window,uint16_t* median_twice) {
    if(!window || !median_twice) { return false; }
    size_t count=(size_t)simple_array_get_count(window);
    if(count==0U || count>8U) { return false; }
    uint8_t sorted[8];
    for(size_t i=0U;i<count;i++) {
        sorted[i]=*(const uint8_t*)simple_array_cget(window,(uint32_t)i);
    }
    for(size_t i=1U;i<count;i++) {
        uint8_t key=sorted[i];
        size_t j=i;
        while(j>0U && sorted[j-1U]>key) { sorted[j]=sorted[j-1U]; j--; }
        sorted[j]=key;
    }
    uint16_t result=0U;
    if(count%2U==1U) { result=(uint16_t)sorted[count/2U]*2U; }
    else { result=(uint16_t)sorted[count/2U-1U]+(uint16_t)sorted[count/2U]; }
    *median_twice=result;
    return true;
}
static bool outside_median_deadband(uint8_t sample,uint16_t median_twice,uint16_t deadband_twice) {
    uint16_t sample_twice=(uint16_t)sample*2U;
    uint16_t delta=(sample_twice>median_twice)?(sample_twice-median_twice):(median_twice-sample_twice);
    return delta>deadband_twice;
}

int32_t b024_train_array_01_app(void* p) {
    UNUSED(p);
    SimpleArray* window = simple_array_alloc(&simple_array_config_uint8_t);
    simple_array_init(window, 4U);
    const uint8_t initial[] = {10U, 12U, 14U, 16U};
    for(uint32_t i = 0; i < 4U; i++) *(uint8_t*)simple_array_get(window, i) = initial[i];
    uint32_t cursor = 0U;
    const uint8_t incoming[] = {18U, 20U};
    for(uint32_t i = 0; i < 2U; i++) {
        *(uint8_t*)simple_array_get(window, cursor) = incoming[i];
        cursor = (cursor + 1U) % simple_array_get_count(window);
    }
    uint32_t sum = 0U; uint8_t min = UINT8_MAX, max = 0U;
    for(uint32_t i = 0; i < simple_array_get_count(window); i++) {
        uint8_t value = *(const uint8_t*)simple_array_cget(window, i);
        sum += value; if(value < min) min = value; if(value > max) max = value;
    }
    furi_check(min == 14U && max == 20U && sum / 4U == 17U);

    const uint8_t robust_values[]={10U,12U,14U,250U};
    for(uint32_t i=0U;i<4U;i++) { *(uint8_t*)simple_array_get(window,i)=robust_values[i]; }
    uint16_t median_times_two=0U;
    furi_check(median_twice_u8(window,&median_times_two) && median_times_two==26U);
    furi_check(outside_median_deadband(250U,median_times_two,100U));
    furi_check(!outside_median_deadband(14U,median_times_two,100U));
    furi_check(simple_array_get_count(window)==4U);

    simple_array_free(window);
    return 0;
}
