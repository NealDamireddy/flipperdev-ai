#include <furi.h>
#include <furi_hal_i2c.h>
#include <stdint.h>

#define TAG "I2cRestart"
#define ADDRESS_7BIT 0x3CU
#define REGISTER_POINTER 0x52U
#define TIMEOUT_MS 100U

int32_t b029_train_i2c_01_app(void* context) {
    UNUSED(context);
    const FuriHalI2cBusHandle* handle = &furi_hal_i2c_handle_external;
    const uint8_t pointer = REGISTER_POINTER;
    uint8_t response[3] = {0U, 0U, 0U};

    furi_hal_i2c_acquire(handle);
    const bool pointer_ok = furi_hal_i2c_tx_ext(
        handle,
        ADDRESS_7BIT,
        false,
        &pointer,
        sizeof(pointer),
        FuriHalI2cBeginStart,
        FuriHalI2cEndAwaitRestart,
        TIMEOUT_MS);
    if(!pointer_ok) {
        furi_hal_i2c_release(handle);
        FURI_LOG_E(TAG, "Register-pointer phase failed");
        return 1;
    }

    const bool read_ok = furi_hal_i2c_rx_ext(
        handle,
        ADDRESS_7BIT,
        false,
        response,
        sizeof(response),
        FuriHalI2cBeginRestart,
        FuriHalI2cEndStop,
        TIMEOUT_MS);
    furi_hal_i2c_release(handle);
    if(!read_ok) {
        FURI_LOG_E(TAG, "Repeated-start response phase failed");
        return 2;
    }

    const uint16_t raw = ((uint16_t)response[0] << 8) | (uint16_t)response[1];
    const int32_t signed_sample = (raw < 0x8000U) ? (int32_t)raw : (int32_t)raw - 65536;
    FURI_LOG_I(TAG, "Signed raw sample %ld, status 0x%02X",
               (long)signed_sample, (unsigned)response[2]);
    return 0;
}
