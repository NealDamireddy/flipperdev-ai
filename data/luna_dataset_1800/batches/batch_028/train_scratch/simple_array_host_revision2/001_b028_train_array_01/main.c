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
    simple_array_free(table);
    return 0;
}
