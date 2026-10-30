#include <furi.h>
#include <furi/core/record.h>
#include <furi/core/thread.h>
#include <gui/gui.h>
#include <gui/modules/number_input.h>
#include <gui/view_holder.h>
#include <stdint.h>

#define BACK_FLAG 0x00000001U

typedef struct {
    FuriThreadId app_thread;
    volatile int32_t saved_value;
    volatile bool has_saved_value;
} NumberEntryContext;

static void number_entry_saved(void* context, int32_t value) {
    NumberEntryContext* state = context;
    state->saved_value = value;
    state->has_saved_value = true;
}

static void number_entry_back(void* context) {
    NumberEntryContext* state = context;
    (void)furi_thread_flags_set(state->app_thread, BACK_FLAG);
}

static bool number_entry_run(
    const char* header,
    int32_t current,
    int32_t minimum,
    int32_t maximum,
    int32_t* saved_value) {
    NumberInput* input = number_input_alloc();
    NumberEntryContext state = {
        .app_thread = furi_thread_get_current_id(),
        .saved_value = current,
        .has_saved_value = false,
    };

    // Install a live result callback and valid range before exposing the view.
    number_input_set_result_callback(input, number_entry_saved, &state, current, minimum, maximum);
    number_input_set_header_text(input, header);

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, number_entry_back, &state);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, number_input_get_view(input));

    const uint32_t flags = furi_thread_flags_wait(BACK_FLAG, FuriFlagWaitAny, FuriWaitForever);
    const bool wait_ok = (flags & FuriFlagError) == 0U;
    const bool back_pressed = (flags & BACK_FLAG) != 0U;

    // Keep input and callback context alive through Back, then detach before freeing.
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    number_input_free(input);

    if(!wait_ok || !back_pressed || !state.has_saved_value) return false;
    *saved_value = state.saved_value;
    return true;
}

typedef struct {
    int32_t lower;
    int32_t upper;
} ThresholdPair;

int32_t b033_train_number_01_app(void* context) {
    UNUSED(context);
    const ThresholdPair original = {.lower = 20, .upper = 80};
    ThresholdPair staged = original;
    int32_t value = 0;

    if(!number_entry_run("LOWER THEN BACK", original.lower, 0, original.upper, &value)) {
        FURI_LOG_I("NumberPair", "No complete pair saved; thresholds remain %ld..%ld",
                   (long)original.lower, (long)original.upper);
        return 0;
    }
    staged.lower = value;

    // Keep the initial value inside the dependent range if the lower endpoint moved up.
    const int32_t upper_initial = (original.upper < staged.lower) ? staged.lower : original.upper;
    if(!number_entry_run("UPPER THEN BACK", upper_initial, staged.lower, 100, &value)) {
        FURI_LOG_I("NumberPair", "Upper edit cancelled; thresholds remain %ld..%ld",
                   (long)original.lower, (long)original.upper);
        return 0;
    }
    staged.upper = value;

    if(staged.lower > staged.upper) {
        FURI_LOG_E("NumberPair", "Invalid staged pair; original thresholds retained");
        return 1;
    }
    const ThresholdPair committed = staged;
    FURI_LOG_I("NumberPair", "Committed thresholds %ld..%ld",
               (long)committed.lower, (long)committed.upper);
    return 0;
}
