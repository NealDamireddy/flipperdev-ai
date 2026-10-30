#include <furi.h>
#include <furi_hal_speaker.h>
#include <math.h>
#include <stdint.h>

typedef struct {
    float frequency;
    float volume;
} AlertProfile;

static bool profile_valid(AlertProfile profile) {
    return profile.frequency >= 20.0f && profile.frequency <= 8000.0f &&
           profile.volume >= 0.0f && profile.volume <= 1.0f;
}

static bool profile_replace(AlertProfile* current, AlertProfile requested) {
    if(current == NULL || !profile_valid(requested)) {
        return false;
    }
    *current = requested;
    return true;
}

static bool play_profile(const AlertProfile* profile) {
    if(profile == NULL || !profile_valid(*profile)) {
        return false;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return false;
    }
    furi_hal_speaker_start(profile->frequency, profile->volume);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    return true;
}

int32_t b058_train_speaker_profile_transaction_app(void* context) {
    UNUSED(context);
    AlertProfile current = {.frequency = 440.0f, .volume = 0.4f};
    AlertProfile before = current;
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = 8001.0f, .volume = 0.2f}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = NAN, .volume = 0.2f}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = 880.0f, .volume = INFINITY}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(profile_replace(&current, (AlertProfile){.frequency = 660.0f, .volume = 0.6f}));
    furi_check(current.frequency == 660.0f && current.volume == 0.6f);
    UNUSED(play_profile(&current));
    return 0;
}
