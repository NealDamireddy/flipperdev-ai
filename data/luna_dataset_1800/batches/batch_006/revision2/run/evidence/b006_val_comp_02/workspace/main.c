#include <furi.h>
#include <furi/core/semaphore.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_comp_02_main(void* context) {
    UNUSED(context);
    FuriSemaphore* slots = furi_semaphore_alloc(1U, 1U);
    BitBuffer* leased = bit_buffer_alloc(2U);
    BitBuffer* pending = bit_buffer_alloc(2U);
    furi_check(slots && leased && pending);
    furi_check(furi_semaphore_acquire(slots, 0U) == FuriStatusOk);
    const uint8_t held[1] = {0x5AU}; bit_buffer_copy_bytes(leased, held, 1U);
    const uint8_t staged[2] = {0xC3U, 0x5AU}; bit_buffer_copy_bits(pending, staged, 13U);
    furi_check(bit_buffer_get_size(pending) == 13U);
    furi_check(furi_semaphore_acquire(slots, 0U) == FuriStatusErrorResource);
    furi_check(furi_semaphore_get_count(slots) == 0U);
    furi_check(bit_buffer_get_size(pending) == 13U);
    furi_check(bit_buffer_get_byte(pending, 0U) == 0xC3U);
    furi_check(bit_buffer_get_byte(pending, 1U) == 0x5AU);
    bit_buffer_reset(leased);
    furi_check(furi_semaphore_release(slots) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(slots) == 1U);
    bit_buffer_free(pending); bit_buffer_free(leased); furi_semaphore_free(slots);
    return 0;
}
