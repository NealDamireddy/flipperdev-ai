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
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, number_input_get_view(input));
    view_holder_set_back_callback(holder, number_entry_back, &state);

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

#include <stdlib.h>

int32_t b033_train_number_03_app(void* context) {
    UNUSED(context);
    size_t capacity = 8U;
    size_t count = 6U;
    size_t head = 6U;
    const uint32_t seed_values[6] = {301U, 302U, 303U, 304U, 305U, 306U};
    uint32_t* history = malloc(capacity * sizeof(uint32_t));
    if(!history) {
        FURI_LOG_E("NumberHistory", "Could not allocate initial history");
        return 1;
    }
    for(size_t i = 0; i < count; i++) {
        history[(head + i) % capacity] = seed_values[i];
    }

    int32_t requested = (int32_t)capacity;
    if(!number_entry_run("HISTORY SLOTS", requested, 3, 12, &requested)) {
        FURI_LOG_I("NumberHistory", "Resize cancelled; old history retained");
        free(history);
        return 0;
    }

    const size_t new_capacity = (size_t)requested;
    uint32_t* replacement = malloc(new_capacity * sizeof(uint32_t));
    if(!replacement) {
        FURI_LOG_E("NumberHistory", "Allocation failed; old buffer was not changed");
        free(history);
        return 2;
    }

    const size_t retained = (count < new_capacity) ? count : new_capacity;
    const size_t first_retained = (head + count - retained) % capacity;
    for(size_t i = 0; i < retained; i++) {
        replacement[i] = history[(first_retained + i) % capacity];
    }

    uint32_t* old_history = history;
    history = replacement;
    capacity = new_capacity;
    head = 0U;
    count = retained;
    free(old_history);

    FURI_LOG_I("NumberHistory", "Committed capacity %u; retained %u newest records",
               (unsigned)capacity, (unsigned)count);
    free(history);
    return 0;
}
