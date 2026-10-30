#include <furi.h>
#include <furi/core/semaphore.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_comp_01_main(void* context) {
    UNUSED(context);
    FuriSemaphore* slots = furi_semaphore_alloc(2U, 2U);
    BitBuffer* first = bit_buffer_alloc(2U);
    BitBuffer* second = bit_buffer_alloc(2U);
    furi_check(slots && first && second);
    furi_check(furi_semaphore_get_count(slots) == 2U);
    furi_check(furi_semaphore_acquire(slots, 0U) == FuriStatusOk);
    const uint8_t frame_a[2] = {0xA1U, 0x02U};
    bit_buffer_copy_bytes(first, frame_a, 2U);
    furi_check(furi_semaphore_acquire(slots, 0U) == FuriStatusOk);
    const uint8_t frame_b[2] = {0xB2U, 0x03U};
    bit_buffer_copy_bytes(second, frame_b, 2U);
    furi_check(furi_semaphore_get_count(slots) == 0U);
    furi_check(bit_buffer_get_size(first) == 16U && bit_buffer_get_byte(first, 0U) == 0xA1U);
    furi_check(bit_buffer_get_size(second) == 16U && bit_buffer_get_byte(second, 0U) == 0xB2U);
    bit_buffer_reset(first);
    furi_check(furi_semaphore_release(slots) == FuriStatusOk);
    bit_buffer_reset(second);
    furi_check(furi_semaphore_release(slots) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(slots) == 2U);
    bit_buffer_free(second); bit_buffer_free(first); furi_semaphore_free(slots);
    return 0;
}
