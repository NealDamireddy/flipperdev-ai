#include <furi.h>
#include <furi_hal_spi.h>
#include <furi_hal_spi_config.h>
#include <stdint.h>

#define TAG "SpiRecord"
#define FRAME_SIZE 6U
#define SPI_TIMEOUT_MS 100U

static uint16_t crc16_ccitt_false(const uint8_t* data, size_t size) {
    uint16_t crc = 0xFFFFU;
    for(size_t i = 0; i < size; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for(uint8_t bit = 0U; bit < 8U; bit++) {
            if((crc & 0x8000U) != 0U) {
                crc = (uint16_t)((crc << 1) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

int32_t b025_train_spi_01_app(void* context) {
    UNUSED(context);
    const FuriHalSpiBusHandle* handle = &furi_hal_spi_bus_handle_external_extra;
    const uint8_t tx[FRAME_SIZE] = {0xB2U, 0U, 0U, 0U, 0U, 0U};
    uint8_t rx[FRAME_SIZE] = {0U};

    furi_hal_spi_bus_handle_init(handle);
    furi_hal_spi_acquire(handle);
    const bool transfer_ok = furi_hal_spi_bus_trx(
        handle, tx, rx, sizeof(tx), SPI_TIMEOUT_MS);
    furi_hal_spi_release(handle);
    furi_hal_spi_bus_handle_deinit(handle);

    if(!transfer_ok) {
        FURI_LOG_E(TAG, "Six-byte transfer reported failure");
        return 1;
    }

    // RX byte zero overlaps the command byte and is not part of the response record.
    const uint16_t calculated_crc = crc16_ccitt_false(&rx[1], 3U);
    const uint16_t received_crc = ((uint16_t)rx[4] << 8) | (uint16_t)rx[5];
    if(calculated_crc != received_crc) {
        FURI_LOG_E(TAG, "Record checksum mismatch");
        return 2;
    }

    const uint8_t version = rx[1];
    const uint16_t raw_offset = ((uint16_t)rx[2] << 8) | (uint16_t)rx[3];
    const int32_t signed_offset = (raw_offset < 0x8000U) ?
                                      (int32_t)raw_offset :
                                      (int32_t)raw_offset - 65536;
    FURI_LOG_I(TAG, "Verified record version %u, signed offset %ld",
               (unsigned)version, (long)signed_offset);
    return 0;
}
