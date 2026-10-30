#include <furi.h>
#include <furi_hal_i2c.h>
#include <furi_hal_i2c_config.h>
#include <stdint.h>

#define TAG "I2cMode"
#define DEVICE_7BIT 0x2AU
#define MODE_REGISTER 0x10U
#define TIMEOUT_MS 100U

static void restore_and_report(uint8_t saved_mode) {
    if(!furi_hal_i2c_write_reg_8(
           &furi_hal_i2c_handle_external, DEVICE_7BIT, MODE_REGISTER, saved_mode, TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Restore write transaction failed");
        return;
    }

    uint8_t restored = 0U;
    if(!furi_hal_i2c_read_reg_8(
           &furi_hal_i2c_handle_external, DEVICE_7BIT, MODE_REGISTER, &restored, TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Restore readback failed");
    } else if(restored == saved_mode) {
        FURI_LOG_I(TAG, "Previous mode restored and read back");
    } else {
        FURI_LOG_E(TAG, "Restore readback differs from saved mode");
    }
}

int32_t b020_train_i2c_02_app(void* context) {
    UNUSED(context);
    const uint8_t requested_mode = 0x03U;
    uint8_t saved_mode = 0U;
    uint8_t observed_mode = 0U;
    int32_t result = 1;

    furi_hal_i2c_acquire(&furi_hal_i2c_handle_external);
    if(!furi_hal_i2c_read_reg_8(
           &furi_hal_i2c_handle_external, DEVICE_7BIT, MODE_REGISTER, &saved_mode, TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Could not read existing mode");
        goto cleanup;
    }

    if(!furi_hal_i2c_write_reg_8(
           &furi_hal_i2c_handle_external, DEVICE_7BIT, MODE_REGISTER, requested_mode, TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Mode write failed; attempting restore");
        restore_and_report(saved_mode);
        goto cleanup;
    }

    if(!furi_hal_i2c_read_reg_8(
           &furi_hal_i2c_handle_external, DEVICE_7BIT, MODE_REGISTER, &observed_mode, TIMEOUT_MS)) {
        FURI_LOG_E(TAG, "Mode readback failed; attempting restore");
        restore_and_report(saved_mode);
        goto cleanup;
    }

    if(observed_mode != requested_mode) {
        FURI_LOG_E(TAG, "Mode readback mismatch; attempting restore");
        restore_and_report(saved_mode);
        goto cleanup;
    }

    FURI_LOG_I(TAG, "Requested mode transaction verified");
    result = 0;

cleanup:
    furi_hal_i2c_release(&furi_hal_i2c_handle_external);
    return result;
}
