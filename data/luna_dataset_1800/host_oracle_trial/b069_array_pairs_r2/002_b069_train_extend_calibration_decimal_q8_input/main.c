#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <limits.h>

typedef struct { uint8_t channel; uint16_t gain_q8; int16_t offset; } Calibration;
static const SimpleArrayConfig calibration_config = {.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(Calibration)};

static bool convert_sample(const SimpleArray* table, uint8_t channel, uint16_t raw, int32_t* output) {
    for(uint32_t i = 0; i < simple_array_get_count(table); i++) {
        const Calibration* item = (const Calibration*)simple_array_cget(table, i);
        if(item->channel == channel) {
            int64_t rounded = ((int64_t)raw * (int64_t)item->gain_q8 + 128LL) / 256LL;
            int64_t adjusted = rounded + (int64_t)item->offset;
            if(adjusted < INT32_MIN || adjusted > INT32_MAX) return false;
            *output = (int32_t)adjusted;
            return true;
        }
    }
    return false;
}


static bool parse_gain_q8_decimal(const char* text,uint16_t* output) {
    if(!text || !output || *text=='\0') { return false; }
    uint64_t whole=0U;
    uint32_t fractional=0U;
    size_t fractional_digits=0U;
    size_t integer_digits=0U;
    bool after_dot=false;
    bool saw_digit=false;
    for(size_t i=0U;text[i]!='\0';i++) {
        char ch=text[i];
        if(ch=='.' && !after_dot) { after_dot=true; continue; }
        if(ch<'0' || ch>'9') { return false; }
        saw_digit=true;
        if(!after_dot) {
            uint32_t digit=(uint32_t)(ch-'0');
            if(whole>255U || whole>(UINT32_MAX-digit)/10U) { return false; }
            whole=whole*10U+digit;
            integer_digits++;
        } else {
            if(fractional_digits>=3U) { return false; }
            fractional=fractional*10U+(uint32_t)(ch-'0');
            fractional_digits++;
        }
    }
    if(!saw_digit || integer_digits==0U || (after_dot && fractional_digits==0U)) { return false; }
    while(fractional_digits<3U) { fractional*=10U; fractional_digits++; }
    uint64_t milli=whole*1000U+fractional;
    if(milli>255996U) { return false; }
    uint64_t q8=(milli*256U+500U)/1000U;
    if(q8>UINT16_MAX) { return false; }
    *output=(uint16_t)q8;
    return true;
}

int32_t b028_train_array_01_app(void* p) {
    UNUSED(p);
    const Calibration input[] = {
        {1U, 256U, 0}, {3U, 320U, -8}, {7U, 128U, 10},
        {9U, UINT16_MAX, INT16_MAX}, {10U, UINT16_MAX, INT16_MIN}
    };
    SimpleArray* table = simple_array_alloc(&calibration_config);
    simple_array_init(table, 5U);
    for(uint32_t i = 0; i < 5U; i++) *(Calibration*)simple_array_get(table, i) = input[i];
    int32_t converted = -999;
    furi_check(convert_sample(table, 3U, 100U, &converted));
    furi_check(converted == 117);
    furi_check(convert_sample(table, 9U, UINT16_MAX, &converted));
    furi_check(converted == 16809471);
    furi_check(convert_sample(table, 10U, 0U, &converted));
    furi_check(converted == -32768);
    furi_check(!convert_sample(table, 11U, 100U, &converted));
    furi_check(converted == -32768);

    uint16_t parsed_gain=0U;
    furi_check(parse_gain_q8_decimal("1.25",&parsed_gain) && parsed_gain==320U);
    Calibration* channel_three=(Calibration*)simple_array_get(table,1U);
    channel_three->gain_q8=parsed_gain;
    furi_check(convert_sample(table,3U,100U,&converted) && converted==117);
    furi_check(parse_gain_q8_decimal("255.996",&parsed_gain) && parsed_gain==UINT16_MAX);
    const char* bad_gain[]={"","+1","-1",".5","1.","1.0000","255.997","256","1e2"," 1"};
    for(size_t i=0U;i<sizeof(bad_gain)/sizeof(bad_gain[0]);i++) {
        parsed_gain=77U;
        furi_check(!parse_gain_q8_decimal(bad_gain[i],&parsed_gain));
        furi_check(parsed_gain==77U);
    }

    simple_array_free(table);
    return 0;
}
