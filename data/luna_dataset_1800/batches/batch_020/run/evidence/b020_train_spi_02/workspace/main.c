#include <furi.h>
#include <furi_hal_spi.h>
#include <furi_hal_spi_config.h>
#include <stdint.h>

#define TAG "SpiCounter"

int32_t b020_train_spi_02_app(void* context) {
    UNUSED(context);
    const FuriHalSpiBusHandle* handle = &furi_hal_spi_bus_handle_external_extra;
    const uint8_t command[2] = {0x03U, 0x24U};
    uint8_t response[2] = {0U, 0U};
    bool command_ok;
    bool response_ok = false;

    furi_hal_spi_bus_handle_init(handle);
    furi_hal_spi_acquire(handle);
    command_ok = furi_hal_spi_bus_tx(handle, command, sizeof(command), 100U);
    if(command_ok) {
        response_ok = furi_hal_spi_bus_rx(handle, response, sizeof(response), 100U);
    }
    furi_hal_spi_release(handle);
    furi_hal_spi_bus_handle_deinit(handle);

    if(!command_ok) {
        FURI_LOG_E(TAG, "SPI register command failed");
        return 1;
    }
    if(!response_ok) {
        FURI_LOG_E(TAG, "SPI register response failed");
        return 2;
    }

    const uint16_t counter = ((uint16_t)response[0] << 8) | (uint16_t)response[1];
    FURI_LOG_I(TAG, "Counter read %u", (unsigned)counter);
    return 0;
}
