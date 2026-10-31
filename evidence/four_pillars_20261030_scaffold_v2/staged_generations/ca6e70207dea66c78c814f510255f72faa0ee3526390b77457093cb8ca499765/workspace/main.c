#include <furi.h>
#include <infrared/infrared.h>
#include <string.h>

typedef struct {
    const char* name;
    uint8_t address_bits;
    uint8_t command_bits;
    uint32_t carrier_hz;
} IrCatalogRow;

static const IrCatalogRow catalog_rows[] = {
    {"NEC", 8, 8, 38000},
    {"SIRC20", 13, 7, 40000},
};

static const size_t catalog_row_count = sizeof(catalog_rows) / sizeof(catalog_rows[0]);

int32_t baseline_app(void* context) {
    (void)context;

    for(size_t i = 0; i < catalog_row_count; i++) {
        const IrCatalogRow* row = &catalog_rows[i];
        InfraredProtocol protocol = infrared_get_protocol_by_name(row->name);

        if(protocol == InfraredProtocolUnknown) {
            furi_check(false);
        }

        if(!infrared_is_protocol_valid(protocol)) {
            furi_check(false);
        }

        uint8_t addr_width = infrared_get_protocol_address_width(protocol);
        uint8_t cmd_width = infrared_get_protocol_command_width(protocol);
        uint32_t carrier = infrared_get_protocol_carrier_frequency(protocol);

        if(addr_width != row->address_bits) {
            furi_check(false);
        }
        if(cmd_width != row->command_bits) {
            furi_check(false);
        }
        if(carrier != row->carrier_hz) {
            furi_check(false);
        }
    }

    InfraredProtocol unknown = infrared_get_protocol_by_name("UNKNOWN_PROTO");
    if(unknown != InfraredProtocolUnknown) {
        furi_check(false);
    }

    return 0;
}
