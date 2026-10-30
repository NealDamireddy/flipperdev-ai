#include <furi.h>
#include <furi_hal_i2c.h>
#include <furi_hal_i2c_config.h>
#include <stdint.h>

#define TAG "I2cSensor"

int32_t b020_train_i2c_01_app(void* context) {
    UNUSED(context);
    const uint8_t address_7bit = 0x48U;
    uint8_t block[3] = {0U};

    furi_hal_i2c_acquire(&furi_hal_i2c_handle_external);
    const bool ok = furi_hal_i2c_read_mem(
        &furi_hal_i2c_handle_external, address_7bit, 0x20U, block, sizeof(block), 100U);
    furi_hal_i2c_release(&furi_hal_i2c_handle_external);

    if(!ok) {
        FURI_LOG_E(TAG, "External read failed at 0x%02X", (unsigned)address_7bit);
        return 1;
    }

    const uint16_t word = ((uint16_t)block[0] << 8) | (uint16_t)block[1];
    const int32_t signed_q8_8 = (word < 0x8000U) ? (int32_t)word : (int32_t)word - 65536;
    const int32_t centi_degrees = (signed_q8_8 * 100) / 256;
    FURI_LOG_I(TAG, "Temperature %ld centi-C, status 0x%02X", (long)centi_degrees, (unsigned)block[2]);
    return 0;
}
