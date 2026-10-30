#include <furi.h>
#include <furi_hal_spi.h>
#include <furi_hal_spi_config.h>
#include <stdint.h>

#define TAG "SpiSample"

int32_t b020_train_spi_01_app(void* context) {
    UNUSED(context);
    const FuriHalSpiBusHandle* handle = &furi_hal_spi_bus_handle_external;
    const uint8_t tx[4] = {0x91U, 0x00U, 0x00U, 0x00U};
    uint8_t rx[4] = {0U};

    furi_hal_spi_bus_handle_init(handle);
    furi_hal_spi_acquire(handle);
    const bool ok = furi_hal_spi_bus_trx(handle, tx, rx, sizeof(tx), 100U);
    furi_hal_spi_release(handle);
    furi_hal_spi_bus_handle_deinit(handle);

    if(!ok) {
        FURI_LOG_E(TAG, "Four-byte SPI sample frame failed");
        return 1;
    }
    if((rx[1] & 0x01U) == 0U) {
        FURI_LOG_I(TAG, "Sample not ready");
        return 2;
    }

    const uint16_t word = ((uint16_t)rx[2] << 8) | (uint16_t)rx[3];
    const int32_t sample = (word < 0x8000U) ? (int32_t)word : (int32_t)word - 65536;
    FURI_LOG_I(TAG, "Ready sample %ld", (long)sample);
    return 0;
}
