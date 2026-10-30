#include <furi.h>
#include <lib/flipper_format/flipper_format.h>
#include <stdint.h>

int32_t b047_test_format_hex_packet_01_app(void* context) {
    UNUSED(context);
    static const uint8_t packet[6] = {0x00U,0x7FU,0x80U,0xA5U,0xFEU,0x11U};
    const uint32_t sequence = 0x01020304U;
    FlipperFormat* format = flipper_format_string_alloc();
    furi_check(format);
    furi_check(flipper_format_write_hex(format, "Payload", packet, 6U));
    furi_check(flipper_format_write_uint32(format, "Sequence", &sequence, 1U));
    furi_check(flipper_format_rewind(format));
    uint8_t decoded[6] = {0U};
    furi_check(flipper_format_read_hex(format, "Payload", decoded, 6U));
    for(size_t i = 0U; i < 6U; ++i) furi_check(decoded[i] == packet[i]);
    uint32_t decoded_sequence = 0U;
    furi_check(flipper_format_read_uint32(format, "Sequence", &decoded_sequence, 1U));
    furi_check(decoded_sequence == sequence);
    flipper_format_free(format);
    return 0;
}
