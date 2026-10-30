#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>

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
    simple_array_free(window);
    return 0;
}
