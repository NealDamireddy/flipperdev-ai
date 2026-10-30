#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>

int32_t b024_train_array_03_app(void* p) {
    UNUSED(p);
    SimpleArray* bytes = simple_array_alloc(&simple_array_config_uint8_t);
    simple_array_init(bytes, 6U);
    const uint8_t frame[] = {0x31U, 0x01U, 0x2CU, 0x03U, 0xE8U, 0x5AU};
    for(uint32_t i = 0; i < 6U; i++) *(uint8_t*)simple_array_get(bytes, i) = frame[i];
    furi_check(simple_array_get_count(bytes) == 6U);
    uint16_t sample = ((uint16_t)*(uint8_t*)simple_array_get(bytes, 1U) << 8) | *(uint8_t*)simple_array_get(bytes, 2U);
    furi_check(*(uint8_t*)simple_array_get(bytes, 0U) == 0x31U && sample == 300U);
    furi_check(*(uint8_t*)simple_array_get(bytes, 5U) == 0x5AU);
    simple_array_reset(bytes);
    simple_array_init(bytes, 3U);
    const uint8_t status[] = {0xA0U, 0x02U, 0x7FU};
    for(uint32_t i = 0; i < 3U; i++) *(uint8_t*)simple_array_get(bytes, i) = status[i];
    furi_check(simple_array_get_count(bytes) == 3U);
    furi_check(*(uint8_t*)simple_array_get(bytes, 0U) == 0xA0U && *(uint8_t*)simple_array_get(bytes, 2U) == 0x7FU);
    simple_array_free(bytes);
    return 0;
}
