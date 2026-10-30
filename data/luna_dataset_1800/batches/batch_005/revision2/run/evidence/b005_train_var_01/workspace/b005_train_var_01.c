#include <furi.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/hex.h>
#include <lib/toolbox/varint.h>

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
    uint32_t decoded_length = 0U;
    furi_check(varint_uint32_unpack(&decoded_length, frame, prefix) == prefix);
    furi_check(decoded_length == sizeof(payload));
    furi_string_free(text);
    return 0;
}
