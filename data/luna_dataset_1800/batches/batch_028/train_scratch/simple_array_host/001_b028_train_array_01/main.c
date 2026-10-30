#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>

typedef struct { uint8_t channel; uint16_t gain_q8; int16_t offset; } Calibration;
static const SimpleArrayConfig calibration_config = {.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(Calibration)};

static bool convert_sample(const SimpleArray* table, uint8_t channel, uint16_t raw, int32_t* output) {
    for(uint32_t i = 0; i < simple_array_get_count(table); i++) {
        const Calibration* item = (const Calibration*)simple_array_cget(table, i);
        if(item->channel == channel) {
            *output = ((int32_t)raw * item->gain_q8 + 128) / 256 + item->offset;
            return true;
        }
    }
    return false;
}

int32_t b028_train_array_01_app(void* p) {
    UNUSED(p);
    const Calibration input[] = {{1U, 256U, 0}, {3U, 320U, -8}, {7U, 128U, 10}};
    SimpleArray* table = simple_array_alloc(&calibration_config);
    simple_array_init(table, 3U);
    for(uint32_t i = 0; i < 3U; i++) *(Calibration*)simple_array_get(table, i) = input[i];
    int32_t converted = -999;
    furi_check(convert_sample(table, 3U, 100U, &converted));
    furi_check(converted == 117);
    furi_check(!convert_sample(table, 9U, 100U, &converted));
    furi_check(converted == 117);
    simple_array_free(table);
    return 0;
}
