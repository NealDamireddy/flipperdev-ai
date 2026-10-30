#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/number_input.h>
#include <stdint.h>

enum {
    APP_EVENT_BACK = 1U,
    APP_EVENT_SAVED = 2U,
    MAX_TENTHS_MM = 1000000U,
    SAMPLE_COUNT = 4U,
};

typedef struct {
    FuriThreadId thread_id;
    int32_t proposed_scale;
    bool saved;
} CalibrationCallbackState;

typedef struct {
    uint32_t scale_um_per_tick;
    uint32_t readings_tenths_mm[SAMPLE_COUNT];
} Calibration;

static const uint32_t raw_ticks[SAMPLE_COUNT] = {0U, 100U, 1250U, 300000U};

static void notify_app(FuriThreadId thread_id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(thread_id, event);
    furi_check((result & FuriFlagError) == 0U);
}

static void back_callback(void* context) {
    FuriThreadId* thread_id = context;
    furi_check(thread_id != NULL);
    notify_app(*thread_id, APP_EVENT_BACK);
}

static void saved_callback(void* context, int32_t number) {
    CalibrationCallbackState* state = context;
    furi_check(state != NULL);
    state->proposed_scale = number;
    state->saved = true;
    notify_app(state->thread_id, APP_EVENT_SAVED);
}

static uint32_t display_scale_editor(NumberInput* input, CalibrationCallbackState* state) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, back_callback, &state->thread_id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, number_input_get_view(input));

    uint32_t flags = furi_thread_flags_wait(
        APP_EVENT_BACK | APP_EVENT_SAVED, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (APP_EVENT_BACK | APP_EVENT_SAVED)) != 0U);

    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}

static bool convert_all(uint32_t scale, uint32_t output[SAMPLE_COUNT]) {
    if(scale < 1U || scale > 5000U || output == NULL) {
        return false;
    }

    uint32_t staged[SAMPLE_COUNT] = {0U};
    for(size_t i = 0U; i < SAMPLE_COUNT; i++) {
        uint64_t product = (uint64_t)raw_ticks[i] * (uint64_t)scale;
        uint64_t rounded = (product + 50U) / 100U;
        if(rounded > (uint64_t)MAX_TENTHS_MM) {
            return false;
        }
        staged[i] = (uint32_t)rounded;
    }

    for(size_t i = 0U; i < SAMPLE_COUNT; i++) {
        output[i] = staged[i];
    }
    return true;
}

static bool calibration_apply(Calibration* committed, uint32_t new_scale) {
    if(committed == NULL) {
        return false;
    }

    uint32_t proposed[SAMPLE_COUNT] = {0U};
    if(!convert_all(new_scale, proposed)) {
        return false;
    }

    committed->scale_um_per_tick = new_scale;
    for(size_t i = 0U; i < SAMPLE_COUNT; i++) {
        committed->readings_tenths_mm[i] = proposed[i];
    }
    return true;
}

static bool readings_equal(const Calibration* calibration, const uint32_t expected[SAMPLE_COUNT]) {
    for(size_t i = 0U; i < SAMPLE_COUNT; i++) {
        if(calibration->readings_tenths_mm[i] != expected[i]) {
            return false;
        }
    }
    return true;
}

int32_t b077_scaled_measurement_app(void* context) {
    UNUSED(context);
    Calibration calibration = {.scale_um_per_tick = 250U, .readings_tenths_mm = {0U}};
    const uint32_t initial_expected[SAMPLE_COUNT] = {0U, 250U, 3125U, 750000U};
    const uint32_t scale_one_expected[SAMPLE_COUNT] = {0U, 1U, 13U, 3000U};
    furi_check(convert_all(250U, calibration.readings_tenths_mm));
    furi_check(readings_equal(&calibration, initial_expected));

    uint32_t scale_one[SAMPLE_COUNT] = {0U};
    furi_check(convert_all(1U, scale_one));
    for(size_t i = 0U; i < SAMPLE_COUNT; i++) {
        furi_check(scale_one[i] == scale_one_expected[i]);
    }

    CalibrationCallbackState callback_state = {
        .thread_id = furi_thread_get_current_id(),
        .proposed_scale = (int32_t)calibration.scale_um_per_tick,
        .saved = false,
    };
    NumberInput* input = number_input_alloc();
    number_input_set_header_text(input, "um per tick");
    number_input_set_result_callback(
        input, saved_callback, &callback_state, (int32_t)calibration.scale_um_per_tick, 1, 5000);
    uint32_t event = display_scale_editor(input, &callback_state);
    number_input_free(input);

    if((event & APP_EVENT_SAVED) != 0U && callback_state.saved) {
        Calibration previous = calibration;
        bool accepted = calibration_apply(&calibration, (uint32_t)callback_state.proposed_scale);
        if(callback_state.proposed_scale == 5000) {
            furi_check(!accepted);
            furi_check(calibration.scale_um_per_tick == previous.scale_um_per_tick);
            furi_check(readings_equal(&calibration, previous.readings_tenths_mm));
        }
    }
    return 0;
}
