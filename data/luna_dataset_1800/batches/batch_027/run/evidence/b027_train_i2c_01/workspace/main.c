#include <furi.h>
#include <furi_hal_i2c.h>
#include <stdint.h>

#define TAG "I2cThreshold"
#define ADDRESS_7BIT 0x36U
#define ACTIVE_LOWER_REG 0x30U
#define ACTIVE_UPPER_REG 0x31U
#define SHADOW_LOWER_REG 0x40U
#define SHADOW_UPPER_REG 0x41U
#define COMMIT_REG 0x42U
#define COMMIT_VALUE 0xA5U
#define REQUESTED_LOWER 25U
#define REQUESTED_UPPER 90U
#define TIMEOUT_MS 100U

static bool read_active_pair(
    const FuriHalI2cBusHandle* handle,
    uint8_t* lower,
    uint8_t* upper) {
    if(!furi_hal_i2c_read_reg_8(
           handle, ADDRESS_7BIT, ACTIVE_LOWER_REG, lower, TIMEOUT_MS)) {
        return false;
    }
    return furi_hal_i2c_read_reg_8(
        handle, ADDRESS_7BIT, ACTIVE_UPPER_REG, upper, TIMEOUT_MS);
}

static bool restore_pair(
    const FuriHalI2cBusHandle* handle,
    uint8_t saved_lower,
    uint8_t saved_upper) {
    if(!furi_hal_i2c_write_reg_8(
           handle, ADDRESS_7BIT, SHADOW_LOWER_REG, saved_lower, TIMEOUT_MS)) {
        return false;
    }
    if(!furi_hal_i2c_write_reg_8(
           handle, ADDRESS_7BIT, SHADOW_UPPER_REG, saved_upper, TIMEOUT_MS)) {
        return false;
    }
    if(!furi_hal_i2c_write_reg_8(
           handle, ADDRESS_7BIT, COMMIT_REG, COMMIT_VALUE, TIMEOUT_MS)) {
        return false;
    }
    uint8_t restored_lower = 0U;
    uint8_t restored_upper = 0U;
    if(!read_active_pair(handle, &restored_lower, &restored_upper)) {
        return false;
    }
    return restored_lower == saved_lower && restored_upper == saved_upper;
}

int32_t b027_train_i2c_01_app(void* context) {
    UNUSED(context);
    const FuriHalI2cBusHandle* handle = &furi_hal_i2c_handle_external;
    uint8_t saved_lower = 0U;
    uint8_t saved_upper = 0U;
    uint8_t observed_lower = 0U;
    uint8_t observed_upper = 0U;
    bool applied = false;
    bool rollback_verified = false;

    furi_hal_i2c_acquire(handle);
    if(!read_active_pair(handle, &saved_lower, &saved_upper)) {
        furi_hal_i2c_release(handle);
        FURI_LOG_E(TAG, "Could not capture original active thresholds");
        return 1;
    }

    const bool lower_staged = furi_hal_i2c_write_reg_8(
        handle, ADDRESS_7BIT, SHADOW_LOWER_REG, REQUESTED_LOWER, TIMEOUT_MS);
    const bool upper_staged = lower_staged && furi_hal_i2c_write_reg_8(
        handle, ADDRESS_7BIT, SHADOW_UPPER_REG, REQUESTED_UPPER, TIMEOUT_MS);
    const bool commit_ok = upper_staged && furi_hal_i2c_write_reg_8(
        handle, ADDRESS_7BIT, COMMIT_REG, COMMIT_VALUE, TIMEOUT_MS);
    if(commit_ok && read_active_pair(handle, &observed_lower, &observed_upper)) {
        applied = observed_lower == REQUESTED_LOWER && observed_upper == REQUESTED_UPPER;
    }

    if(!applied) {
        rollback_verified = restore_pair(handle, saved_lower, saved_upper);
    }
    furi_hal_i2c_release(handle);

    if(applied) {
        FURI_LOG_I(TAG, "Active threshold pair verified: %u..%u",
                   (unsigned)observed_lower, (unsigned)observed_upper);
        return 0;
    }
    if(rollback_verified) {
        FURI_LOG_E(TAG, "Update not verified; original pair restored");
    } else {
        FURI_LOG_E(TAG, "Update not verified; rollback state is uncertain");
    }
    return 2;
}
