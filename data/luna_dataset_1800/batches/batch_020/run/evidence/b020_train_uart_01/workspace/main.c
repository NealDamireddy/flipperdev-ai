#include <furi.h>
#include <furi_hal_serial.h>
#include <furi_hal_serial_control.h>
#include <stdint.h>

#define TAG "UartBinary"

static uint8_t xor_checksum(const uint8_t* bytes, size_t size) {
    uint8_t checksum = 0U;
    for(size_t i = 0U; i < size; i++) checksum ^= bytes[i];
    return checksum;
}

int32_t b020_train_uart_01_app(void* context) {
    UNUSED(context);
    const uint32_t baud = 115200U;
    uint8_t frame[7] = {0xA5U, 0x31U, 3U, 0x12U, 0U, 8U, 0U};
    frame[6] = xor_checksum(frame, 6U);

    FuriHalSerialHandle* handle = furi_hal_serial_control_acquire(FuriHalSerialIdUsart);
    if(!handle) {
        FURI_LOG_E(TAG, "USART is busy");
        return 1;
    }
    if(!furi_hal_serial_is_baud_rate_supported(handle, baud)) {
        FURI_LOG_E(TAG, "Requested baud is unsupported");
        furi_hal_serial_control_release(handle);
        return 2;
    }

    furi_hal_serial_init(handle, baud);
    furi_hal_serial_configure_framing(
        handle, FuriHalSerialDataBits8, FuriHalSerialParityNone, FuriHalSerialStopBits1);
    furi_hal_serial_tx(handle, frame, sizeof(frame));
    furi_hal_serial_tx_wait_complete(handle);
    furi_hal_serial_control_release(handle);

    FURI_LOG_I(TAG, "Binary request transmitted; peer effect is not observed");
    return 0;
}
