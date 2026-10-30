#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b006_train_hex_02_app(void* context) {
    UNUSED(context);
uint8_t b[4]={0U}; furi_check(hex_chars_to_uint8("01203412",b));
    uint16_t length=(uint16_t)(((uint16_t)b[0]<<8)|b[1]); uint16_t tag=(uint16_t)(((uint16_t)b[3]<<8)|b[2]);
    furi_check(length==0x0120U && tag==0x1234U);
    return 0;
}
