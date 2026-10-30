#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/text_input.h>
#include <string.h>
#include <stdint.h>

enum { APP_EVENT_BACK = 1U, APP_EVENT_CALLBACK = 2U };
typedef struct { FuriThreadId thread_id; } AppSignal;

static void notify_app(FuriThreadId thread_id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(thread_id, event);
    furi_check((result & FuriFlagError) == 0U);
}

static void back_callback(void* context) {
    FuriThreadId* thread_id = context;
    notify_app(*thread_id, APP_EVENT_BACK);
}

static uint32_t display_until_event(View* view, FuriThreadId* thread_id) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, back_callback, thread_id);
    uint32_t flags = furi_thread_flags_wait(
        APP_EVENT_BACK | APP_EVENT_CALLBACK, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (APP_EVENT_BACK | APP_EVENT_CALLBACK)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}

typedef struct { AppSignal signal; bool accepted; } CodeState;
static bool device_code_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    size_t length = strlen(text);
    bool valid = length == 6U && text[0] >= 'A' && text[0] <= 'Z';
    for(size_t i = 1U; valid && i < length; i++) valid = text[i] >= '0' && text[i] <= '9';
    if(!valid) furi_string_set_str(error, "Use one letter and five digits");
    return valid;
}
static void code_result(void* context) { CodeState* state = context; state->accepted = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_textinput_01_app(void* context) {
    UNUSED(context);
CodeState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    char buffer[7] = ""; TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Device code"); text_input_set_minimum_length(input, 6U);
    text_input_set_validator(input, device_code_validator, &state);
    text_input_set_result_callback(input, code_result, &state, buffer, sizeof(buffer), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.accepted) {
        furi_check(strlen(buffer) == 6U);
        uint8_t prefix = (uint8_t)buffer[0]; uint32_t sequence = 0U;
        for(size_t i = 1U; i < 6U; i++) sequence = sequence * 10U + (uint32_t)(buffer[i] - '0');
        furi_check(prefix >= 'A' && prefix <= 'Z'); UNUSED(sequence);
    }
    text_input_free(input);
    return 0;
}
