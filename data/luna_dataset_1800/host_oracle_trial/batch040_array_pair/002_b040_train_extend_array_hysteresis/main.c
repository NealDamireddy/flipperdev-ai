#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>


static uint32_t classify_with_hysteresis(const SimpleArray* thresholds,uint16_t sample,uint32_t prior,uint16_t deadband){
    uint32_t count=simple_array_get_count(thresholds); if(prior>count)prior=count;
    while(prior<count){uint16_t edge=*(const uint16_t*)simple_array_cget(thresholds,prior);uint32_t enter=(uint32_t)edge+deadband;if((uint32_t)sample<enter)break;prior++;}
    while(prior>0U){uint16_t edge=*(const uint16_t*)simple_array_cget(thresholds,prior-1U);uint16_t leave=edge>deadband?(uint16_t)(edge-deadband):0U;if(sample>=leave)break;prior--; }
    return prior;
}

int32_t b024_train_array_04_app(void* p) {
    UNUSED(p);
    const uint16_t source[] = {42U, 10U, 50U, 20U, 32U};
    SimpleArray* thresholds = simple_array_alloc(&((const SimpleArrayConfig){.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(uint16_t)}));
    simple_array_init(thresholds, 5U);
    for(uint32_t i = 0; i < 5U; i++) *(uint16_t*)simple_array_get(thresholds, i) = source[i];
    for(uint32_t i = 1U; i < 5U; i++) {
        uint16_t key = *(uint16_t*)simple_array_get(thresholds, i); uint32_t j = i;
        while(j > 0U && *(uint16_t*)simple_array_get(thresholds, j - 1U) > key) {
            *(uint16_t*)simple_array_get(thresholds, j) = *(uint16_t*)simple_array_get(thresholds, j - 1U); j--;
        }
        *(uint16_t*)simple_array_get(thresholds, j) = key;
    }
    uint16_t sample = 37U; uint32_t band = 0U;
    while(band < simple_array_get_count(thresholds) && *(const uint16_t*)simple_array_cget(thresholds, band) < sample) band++;
    furi_check(band == 3U);
    furi_check(*(const uint16_t*)simple_array_cget(thresholds, 2U) == 32U);
    furi_check(*(const uint16_t*)simple_array_cget(thresholds, 3U) == 42U);
    furi_check(classify_with_hysteresis(thresholds,37U,0U,2U)==3U);
    furi_check(classify_with_hysteresis(thresholds,31U,3U,2U)==3U);
    furi_check(classify_with_hysteresis(thresholds,29U,3U,2U)==2U);
    furi_check(classify_with_hysteresis(thresholds,33U,2U,2U)==2U);
    furi_check(classify_with_hysteresis(thresholds,34U,2U,2U)==3U);
    furi_check(classify_with_hysteresis(thresholds,0U,3U,2U)==0U);
    furi_check(classify_with_hysteresis(thresholds,UINT16_MAX,0U,2U)==5U);
    simple_array_free(thresholds);
    return 0;
}
