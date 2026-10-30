#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_args_02_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("SAMPLE 0x2A 07FF");
    FuriString* command = furi_string_alloc();
    FuriString* sequence_text = furi_string_alloc();
    FuriString* payload_text = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, command));
    furi_check(furi_string_equal_str(command, "SAMPLE"));
    furi_check(args_read_string_and_trim(args, sequence_text));
    furi_check(args_read_string_and_trim(args, payload_text));
    furi_check(furi_string_empty(args));
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(sequence_text), &end, &sequence, 0U) == StrintParseNoError);
    furi_check(*end == '\0' && sequence == 42U);
    uint8_t payload[2] = {0U, 0U};
    furi_check(args_read_hex_bytes(payload_text, payload, sizeof(payload)));
    furi_check(payload[0] == 7U && payload[1] == 0xFFU);
    uint8_t prefix[5] = {0U};
    furi_check(varint_uint32_pack(sequence, prefix) == 1U && prefix[0] == 42U);
    furi_string_free(payload_text); furi_string_free(sequence_text);
    furi_string_free(command); furi_string_free(args);
    return 0;
}
