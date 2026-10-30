#include <furi.h>
#include <furi_hal_speaker.h>
#include <math.h>
#include <stdint.h>

typedef struct {
    float frequency;
    float volume;
    uint32_t duration_ms;
} CueNote;

static bool valid_note(const CueNote* note) {
    if(note == NULL) {
        return false;
    }
    if(!(note->frequency >= 20.0f && note->frequency <= 8000.0f)) {
        return false;
    }
    if(!(note->volume >= 0.0f && note->volume <= 1.0f)) {
        return false;
    }
    if(note->duration_ms == 0U || note->duration_ms > 250U) {
        return false;
    }
    return true;
}

static bool valid_sequence(const CueNote* notes, size_t count) {
    if(notes == NULL || count == 0U || count > 3U) {
        return false;
    }
    for(size_t i = 0U; i < count; i++) {
        if(!valid_note(&notes[i])) {
            return false;
        }
    }
    return true;
}

static void play_sequence(const CueNote* notes, size_t count) {
    if(!valid_sequence(notes, count)) {
        return;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return;
    }
    for(size_t i = 0U; i < count; i++) {
        furi_hal_speaker_start(notes[i].frequency, notes[i].volume);
        furi_delay_ms(notes[i].duration_ms);
        furi_hal_speaker_stop();
    }
    furi_hal_speaker_release();
}

int32_t b058_train_speaker_validated_sequence_app(void* context) {
    UNUSED(context);
    const CueNote sequence[] = {
        {.frequency = 440.0f, .volume = 0.35f, .duration_ms = 30U},
        {.frequency = 660.0f, .volume = 0.45f, .duration_ms = 30U},
        {.frequency = 880.0f, .volume = 0.55f, .duration_ms = 30U},
    };
    CueNote invalid = {.frequency = NAN, .volume = 0.5f, .duration_ms = 30U};
    CueNote infinite = {.frequency = INFINITY, .volume = 0.5f, .duration_ms = 30U};
    CueNote bad_volume = {.frequency = 440.0f, .volume = INFINITY, .duration_ms = 30U};
    CueNote bad_duration = {.frequency = 440.0f, .volume = 0.5f, .duration_ms = 251U};
    furi_check(valid_sequence(sequence, 3U));
    furi_check(!valid_note(&invalid));
    furi_check(!valid_note(&infinite));
    furi_check(!valid_note(&bad_volume));
    furi_check(!valid_note(&bad_duration));
    play_sequence(sequence, 3U);
    return 0;
}
