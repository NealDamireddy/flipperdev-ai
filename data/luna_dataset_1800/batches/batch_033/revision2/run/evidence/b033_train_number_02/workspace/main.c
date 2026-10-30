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

int32_t b033_train_number_02_app(void* context) {
    UNUSED(context);
    const int32_t raw[] = {-180, 25, 430};
    int32_t corrected[] = {-180, 25, 430};
    int32_t committed_offset = 0;
    int32_t proposed_offset = 0;

    if(!number_entry_run("SIGNED OFFSET", committed_offset, -80, 80, &proposed_offset)) {
        FURI_LOG_I("NumberOffset", "No saved correction; offset remains %ld",
                   (long)committed_offset);
        return 0;
    }

    int32_t staged[COUNT_OF(raw)];
    bool valid = true;
    for(size_t i = 0; i < COUNT_OF(raw); i++) {
        const int64_t candidate = (int64_t)raw[i] + (int64_t)proposed_offset;
        if(candidate < -200 || candidate > 500) {
            valid = false;
            break;
        }
        staged[i] = (int32_t)candidate;
    }

    if(!valid) {
        FURI_LOG_E("NumberOffset", "Correction rejected; old offset and readings retained");
        return 1;
    }

    committed_offset = proposed_offset;
    for(size_t i = 0; i < COUNT_OF(raw); i++) corrected[i] = staged[i];
    FURI_LOG_I("NumberOffset", "Committed offset %ld; corrected %ld, %ld, %ld",
               (long)committed_offset, (long)corrected[0], (long)corrected[1],
               (long)corrected[2]);
    return 0;
}
