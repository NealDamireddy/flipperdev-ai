#include <furi.h>
#include <furi/core/semaphore.h>
#include <lib/toolbox/bit_buffer.h>


int32_t b009_val_frame_01_main(void* context) {
    UNUSED(context);
    FuriSemaphore* slots = furi_semaphore_alloc(1U, 1U); BitBuffer* packet = bit_buffer_alloc(1U); furi_check(slots && packet); bit_buffer_reset(packet);
    furi_check(furi_semaphore_acquire(slots, 0U) == FuriStatusOk);
    bit_buffer_append_bit(packet, true); bit_buffer_append_bit(packet, false); bit_buffer_append_bit(packet, true);
    furi_check(bit_buffer_get_size(packet) == 3U && bit_buffer_has_partial_byte(packet));
    bit_buffer_append_bit(packet, false); bit_buffer_append_bit(packet, true); bit_buffer_append_bit(packet, true); bit_buffer_append_bit(packet, false); bit_buffer_append_bit(packet, true);
    furi_check(bit_buffer_get_size(packet) == 8U && bit_buffer_get_byte(packet, 0U) == 0xB5U);
    bit_buffer_reset(packet); furi_check(furi_semaphore_release(slots) == FuriStatusOk); furi_check(furi_semaphore_get_count(slots) == 1U);
    bit_buffer_free(packet); furi_semaphore_free(slots);
    return 0;
}
