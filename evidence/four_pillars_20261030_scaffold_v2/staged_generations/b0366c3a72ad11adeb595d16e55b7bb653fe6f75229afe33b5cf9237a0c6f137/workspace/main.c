#include <furi.h>
#include <lib/flipper_format/flipper_format.h>
#include <lib/protocol_dict/protocol_dict.h>
#include <lib/protocol_dict/protocol_dict_manchester.h>

int32_t baseline_app(void* context) {
    (void)context;

    // Zero-initialize an encoder state
    ProtocolDictManchesterEncoder encoder;
    memset(&encoder, 0, sizeof(ProtocolDictManchesterEncoder));

    // Reset it
    protocol_dict_manchester_encoder_reset(&encoder);

    // Encode a first bit of true and verify ShortLow with advance=true
    bool advance = true;
    ProtocolDictManchesterSymbol symbol = protocol_dict_manchester_encoder_encode_bit(&encoder, true, &advance);
    furi_check(symbol == ProtocolDictManchesterSymbolShortLow);
    furi_check(advance == true);

    // Reset and encode a first bit of false; verify ShortHigh with advance=true
    protocol_dict_manchester_encoder_reset(&encoder);
    advance = true;
    symbol = protocol_dict_manchester_encoder_encode_bit(&encoder, false, &advance);
    furi_check(symbol == ProtocolDictManchesterSymbolShortHigh);
    furi_check(advance == true);

    return 0;
}
