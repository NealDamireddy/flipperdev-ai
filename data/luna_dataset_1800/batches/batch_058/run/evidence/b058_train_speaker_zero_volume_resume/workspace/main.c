#include <furi.h>
#include <furi_hal_speaker.h>
#include <stdint.h>

static bool bounded_frequency(float frequency) {
    return frequency >= 20.0f && frequency <= 8000.0f;
}

static bool bounded_volume(float volume) {
    return volume >= 0.0f && volume <= 1.0f;
}

int32_t b058_train_speaker_zero_volume_resume_app(void* context) {
    UNUSED(context);
    const float frequency = 523.25f;
    const float initial_volume = 0.65f;
    const float resumed_volume = 0.4f;
    if(!bounded_frequency(frequency) || !bounded_volume(initial_volume) ||
       !bounded_volume(resumed_volume)) {
        return 0;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return 0;
    }
    furi_hal_speaker_start(frequency, initial_volume);
    furi_hal_speaker_set_volume(0.0f);
    furi_hal_speaker_start(frequency, resumed_volume);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    return 0;
}
