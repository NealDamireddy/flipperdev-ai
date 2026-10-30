#include <infrared.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

static uint32_t width_mask(uint8_t width) {
    if(width == 0U) return 0U;
    if(width >= 32U) return UINT32_MAX;
    return (1UL << width) - 1U;
}

typedef struct {
    const char* name;
    InfraredProtocol protocol;
    uint8_t address_bits;
    uint8_t command_bits;
    uint32_t frequency;
} ProtocolRow;

int32_t b037_test_ir_meta_01_app(void* context) {
    (void)context;
    static const ProtocolRow rows[] = {
        {"NEC", InfraredProtocolNEC, 8U, 8U, 38000U},
        {"SIRC20", InfraredProtocolSIRC20, 13U, 7U, 40000U},
    };
    for(size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        const InfraredProtocol protocol = infrared_get_protocol_by_name(rows[i].name);
        if(!infrared_is_protocol_valid(protocol) || protocol != rows[i].protocol) return 1;
        if(strcmp(infrared_get_protocol_name(protocol), rows[i].name) != 0) return 2;
        if(infrared_get_protocol_address_length(protocol) != rows[i].address_bits) return 3;
        if(infrared_get_protocol_command_length(protocol) != rows[i].command_bits) return 4;
        if(infrared_get_protocol_frequency(protocol) != rows[i].frequency) return 5;
        const uint32_t address = (rows[i].address_bits == 8U) ? 0x10U : 0x1234U;
        const uint32_t command = 0x2AU;
        if((address & ~width_mask(rows[i].address_bits)) != 0U) return 6;
        if((command & ~width_mask(rows[i].command_bits)) != 0U) return 7;
    }
    const InfraredProtocol unknown = infrared_get_protocol_by_name("NO_SUCH_FORMAT");
    if(unknown != InfraredProtocolUnknown || infrared_is_protocol_valid(unknown)) return 8;
    return 0;
}

int32_t b037_test_ir_meta_01_app(void*);
int main(void){return b037_test_ir_meta_01_app(0);}
