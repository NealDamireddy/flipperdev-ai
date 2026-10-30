#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>

typedef struct { uint64_t lot; uint64_t quantity; } InventoryRecord;
static bool parse_inventory(const uint8_t* lot_bytes, const uint8_t* quantity_bytes, InventoryRecord* output) {
    bool lot_valid = false;
    bool quantity_valid = false;
    const uint64_t lot = bit_lib_bytes_to_num_bcd(lot_bytes, 3U, &lot_valid);
    const uint64_t quantity = bit_lib_bytes_to_num_bcd(quantity_bytes, 2U, &quantity_valid);
    if(!lot_valid || !quantity_valid) return false;
    output->lot = lot;
    output->quantity = quantity;
    return true;
}
int32_t b039_val_bitlib_02_app(void* context) {
    UNUSED(context);
    static const uint8_t lot[3] = {0x12U,0x34U,0x56U};
    static const uint8_t quantity[2] = {0x00U,0x78U};
    InventoryRecord record = {0U,0U};
    furi_check(parse_inventory(lot, quantity, &record));
    furi_check(record.lot == 123456U && record.quantity == 78U);
    const uint8_t malformed_quantity[2] = {0x0AU,0x78U};
    InventoryRecord sentinel = {7654321U, 99U};
    furi_check(!parse_inventory(lot, malformed_quantity, &sentinel));
    furi_check(sentinel.lot == 7654321U && sentinel.quantity == 99U);
    return 0;
}