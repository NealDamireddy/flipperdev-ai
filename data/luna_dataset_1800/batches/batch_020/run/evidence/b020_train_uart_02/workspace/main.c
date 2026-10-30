#include <furi.h>
#include <furi_hal_serial.h>
#include <furi_hal_serial_control.h>
#include <stdint.h>
#include <stdio.h>

#define TAG "UartConfig"

int32_t b020_train_uart_02_app(void* context) {
    UNUSED(context);
    const uint32_t baud = 115200U;
    const uint32_t period_ms = 250U;
    const uint8_t count = 8U;
    char line[32];

    if(period_ms < 10U || period_ms > 5000U || count == 0U || count > 64U) {
        FURI_LOG_E(TAG, "Configuration fields out of range");
        return 1;
    }
    const int formatted = snprintf(
        line, sizeof(line), "SET,RATE,%lu,COUNT,%u\r\n", (unsigned long)period_ms, (unsigned)count);
    if(formatted < 0 || (size_t)formatted >= sizeof(line)) {
        FURI_LOG_E(TAG, "Configuration line did not fit");
        return 2;
    }

    FuriHalSerialHandle* handle = furi_hal_serial_control_acquire(FuriHalSerialIdUsart);
    if(!handle) {
        FURI_LOG_E(TAG, "USART is busy");
        return 3;
    }
    if(!furi_hal_serial_is_baud_rate_supported(handle, baud)) {
        FURI_LOG_E(TAG, "Requested baud is unsupported");
        furi_hal_serial_control_release(handle);
        return 4;
    }

    furi_hal_serial_init(handle, baud);
    furi_hal_serial_configure_framing(
        handle, FuriHalSerialDataBits8, FuriHalSerialParityNone, FuriHalSerialStopBits1);
    furi_hal_serial_tx(handle, (const uint8_t*)line, (size_t)formatted);
    furi_hal_serial_tx_wait_complete(handle);
    furi_hal_serial_control_release(handle);

    FURI_LOG_I(TAG, "ASCII configuration transmitted; peer acceptance is unknown");
    return 0;
}
