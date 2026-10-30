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

typedef struct { AppSignal signal; bool complete; } EndpointState;
static bool endpoint_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context); const char* colon = strchr(text, ':'); bool valid = colon && colon != text && colon[1] != '\0' && strchr(colon + 1, ':') == NULL;
    uint32_t port = 0U;
    if(valid) {
        for(const char* p = colon + 1; *p; p++) {
            if(*p < '0' || *p > '9') { valid = false; break; }
            uint32_t digit = (uint32_t)(*p - '0');
            if(port > (65535U - digit) / 10U) { valid = false; break; }
            port = port * 10U + digit;
        }
        if(port == 0U) valid = false;
    }
    if(!valid) furi_string_set_str(error, "Expected host:port with port 1-65535");
    return valid;
}
static void endpoint_result(void* context) { EndpointState* state = context; state->complete = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_textinput_03_app(void* context) {
    UNUSED(context);
EndpointState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    char endpoint[48] = ""; TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Host and port"); text_input_set_minimum_length(input, 3U);
    text_input_set_validator(input, endpoint_validator, &state);
    text_input_set_result_callback(input, endpoint_result, &state, endpoint, sizeof(endpoint), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.complete) {
        char* colon = strchr(endpoint, ':'); furi_check(colon != NULL); *colon = '\0';
        uint32_t port = 0U;
        for(const char* p = colon + 1; *p; p++) { uint32_t digit = (uint32_t)(*p - '0'); furi_check(port <= (65535U - digit) / 10U); port = port * 10U + digit; }
        furi_check(port > 0U && port <= 65535U && strlen(endpoint) > 0U);
    }
    text_input_free(input);
    return 0;
}
