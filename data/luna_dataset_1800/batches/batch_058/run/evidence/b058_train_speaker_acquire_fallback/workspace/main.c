#include <furi.h>
#include <furi_hal_speaker.h>
#include <stdint.h>

typedef struct {
    bool pending;
    uint32_t completed;
} AlertState;

static bool play_pending_alert(AlertState* state, uint32_t timeout) {
    if(state == NULL || !state->pending) {
        return false;
    }
    if(!furi_hal_speaker_acquire(timeout)) {
        return false;
    }
    furi_hal_speaker_start(880.0f, 0.5f);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    state->pending = false;
    state->completed++;
    return true;
}

int32_t b058_train_speaker_acquire_fallback_app(void* context) {
    UNUSED(context);
    AlertState state = {.pending = true, .completed = 4U};
    AlertState before = state;
    bool played = play_pending_alert(&state, 10U);
    if(!played) {
        furi_check(state.pending == before.pending);
        furi_check(state.completed == before.completed);
    } else {
        furi_check(!state.pending);
        furi_check(state.completed == before.completed + 1U);
    }
    return 0;
}
