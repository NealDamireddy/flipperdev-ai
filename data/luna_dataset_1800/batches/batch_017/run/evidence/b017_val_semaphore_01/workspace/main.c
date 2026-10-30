#include <furi.h>

typedef struct {
    FuriSemaphore* slot_free;
    FuriSemaphore* item_ready;
    uint32_t item;
    int32_t result;
} Handoff;

static int32_t producer(void* context) {
    Handoff* h = context;
    for(uint32_t i = 0U; i < 3U; ++i) {
        if(furi_semaphore_acquire(h->slot_free, FuriWaitForever) != FuriStatusOk) return 1;
        h->item = 40U + i;
        if(furi_semaphore_release(h->item_ready) != FuriStatusOk) return 2;
    }
    return 0;
}

int32_t b017_val_semaphore_01_main(void* context) {
    UNUSED(context);
    Handoff h = {0};
    h.slot_free = furi_semaphore_alloc(1U, 1U);
    h.item_ready = furi_semaphore_alloc(1U, 0U);
    furi_check(h.slot_free && h.item_ready);
    FuriThread* worker = furi_thread_alloc_ex("SlotProducer", 1024U, producer, &h);
    furi_check(worker);
    furi_thread_start(worker);
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_check(furi_semaphore_acquire(h.item_ready, FuriWaitForever) == FuriStatusOk);
        furi_check(h.item == 40U + i);
        furi_check(furi_semaphore_release(h.slot_free) == FuriStatusOk);
    }
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(h.slot_free) == 1U);
    furi_check(furi_semaphore_get_count(h.item_ready) == 0U);
    furi_thread_free(worker);
    furi_semaphore_free(h.item_ready);
    furi_semaphore_free(h.slot_free);
    return 0;
}
