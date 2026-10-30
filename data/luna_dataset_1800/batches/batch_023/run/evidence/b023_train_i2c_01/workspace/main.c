#include <furi.h>
#include <furi_hal_i2c.h>
#include <stdint.h>

#define TAG "I2cField"
#define I2C_ADDRESS 0x32U
#define CONTROL_REGISTER 0x21U
#define MODE_MASK 0x0CU
#define MODE_VALUE 0x08U
#define TRANSFER_TIMEOUT_MS 100U

int32_t b023_train_i2c_01_app(void* context) {
    UNUSED(context);
    const FuriHalI2cBusHandle* handle = &furi_hal_i2c_handle_external;
    uint8_t original = 0U;
    uint8_t observed = 0U;
    bool ok = false;
    bool rollback_verified = false;

    furi_hal_i2c_acquire(handle);

    if(!furi_hal_i2c_read_reg_8(
           handle, I2C_ADDRESS, CONTROL_REGISTER, &original, TRANSFER_TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Initial control-register read failed");
        furi_hal_i2c_release(handle);
        return 1;
    }

    const uint8_t requested = (uint8_t)((original & (uint8_t)~MODE_MASK) | MODE_VALUE);
    const bool write_ok = furi_hal_i2c_write_reg_8(
        handle, I2C_ADDRESS, CONTROL_REGISTER, requested, TRANSFER_TIMEOUT_MS);
    if(write_ok &&
       furi_hal_i2c_read_reg_8(
           handle, I2C_ADDRESS, CONTROL_REGISTER, &observed, TRANSFER_TIMEOUT_MS)) {
        const bool mode_matches = (observed & MODE_MASK) == MODE_VALUE;
        const bool unowned_bits_match = (observed & (uint8_t)~MODE_MASK) ==
                                        (original & (uint8_t)~MODE_MASK);
        if(mode_matches && unowned_bits_match) {
            ok = true;
            FURI_LOG_I(TAG, "Mode verified: original 0x%02X, observed 0x%02X",
                       (unsigned)original, (unsigned)observed);
        }
    }

    if(!ok) {
        // A failed write or failed/mismatched verification leaves state uncertain.
        if(furi_hal_i2c_write_reg_8(
               handle, I2C_ADDRESS, CONTROL_REGISTER, original, TRANSFER_TIMEOUT_MS) &&
           furi_hal_i2c_read_reg_8(
               handle, I2C_ADDRESS, CONTROL_REGISTER, &observed, TRANSFER_TIMEOUT_MS)) {
            rollback_verified = (observed == original);
        }
    }

    furi_hal_i2c_release(handle);
    if(ok) return 0;
    if(rollback_verified) {
        FURI_LOG_E(TAG, "Requested mode not verified; saved byte restored");
    } else {
        FURI_LOG_E(TAG, "Requested mode not verified; peripheral state is uncertain");
    }
    return 2;
}
