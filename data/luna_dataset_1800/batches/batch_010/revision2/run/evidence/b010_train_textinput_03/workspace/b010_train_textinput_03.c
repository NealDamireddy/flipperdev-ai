#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/text_input.h>
#include <stdint.h>
#include <string.h>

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

typedef enum { EndpointEntry, EndpointConfirmation, EndpointConfirmed } EndpointPhase;
typedef struct {
    AppSignal signal;
    bool entry_complete;
    bool confirmation_complete;
    EndpointPhase phase;
    char parsed_host[32];
    uint16_t parsed_port;
} EndpointState;

static bool parse_endpoint(const char* text, char* host, size_t host_capacity, uint16_t* port_out) {
    const char* colon = strchr(text, ':');
    if(!colon || colon == text || strchr(colon + 1, ':')) return false;
    size_t host_length = (size_t)(colon - text);
    if(host_length >= host_capacity) return false;
    for(size_t i = 0U; i < host_length; i++) {
        char c = text[i];
        bool allowed = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                       (c >= '0' && c <= '9') || c == '.' || c == '-';
        if(!allowed) return false;
    }
    if(text[0] == '.' || text[0] == '-' || text[host_length - 1U] == '.' || text[host_length - 1U] == '-') return false;
    const char* digits = colon + 1;
    if(*digits == '\0') return false;
    uint32_t port = 0U;
    for(const char* p = digits; *p; p++) {
        if(*p < '0' || *p > '9') return false;
        uint32_t digit = (uint32_t)(*p - '0');
        if(port > (65535U - digit) / 10U) return false;
        port = port * 10U + digit;
    }
    if(port == 0U) return false;
    memcpy(host, text, host_length);
    host[host_length] = '\0';
    *port_out = (uint16_t)port;
    return true;
}
static bool endpoint_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    char host[32];
    uint16_t port = 0U;
    bool valid = parse_endpoint(text, host, sizeof(host), &port);
    if(!valid) furi_string_set_str(error, "Use host:port; port must be 1-65535");
    return valid;
}
static void endpoint_result(void* context) {
    EndpointState* state = context;
    state->entry_complete = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static bool confirmation_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    bool valid = strcmp(text, "YES") == 0;
    if(!valid) furi_string_set_str(error, "Type YES to confirm");
    return valid;
}
static void confirmation_result(void* context) {
    EndpointState* state = context;
    state->confirmation_complete = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}

int32_t b010_train_textinput_03_app(void* context) {
    UNUSED(context);
    EndpointState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    state.phase = EndpointEntry;
    char endpoint[48] = "";
    TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Host and port");
    text_input_set_minimum_length(input, 3U);
    text_input_set_validator(input, endpoint_validator, &state);
    text_input_set_result_callback(input, endpoint_result, &state, endpoint, sizeof(endpoint), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    text_input_free(input);
    if((flags & APP_EVENT_BACK) || !(flags & APP_EVENT_CALLBACK) || !state.entry_complete) return 0;

    furi_check(state.phase == EndpointEntry);
    furi_check(parse_endpoint(endpoint, state.parsed_host, sizeof(state.parsed_host), &state.parsed_port));
    state.phase = EndpointConfirmation;
    char confirmation[4] = "";
    TextInput* confirm = text_input_alloc();
    text_input_set_header_text(confirm, "Type YES to confirm");
    text_input_set_minimum_length(confirm, 3U);
    text_input_set_validator(confirm, confirmation_validator, &state);
    text_input_set_result_callback(confirm, confirmation_result, &state, confirmation, sizeof(confirmation), true);
    flags = display_until_event(text_input_get_view(confirm), &state.signal.thread_id);
    text_input_free(confirm);
    if((flags & APP_EVENT_CALLBACK) && state.confirmation_complete) {
        furi_check(state.phase == EndpointConfirmation);
        furi_check(strcmp(confirmation, "YES") == 0);
        state.phase = EndpointConfirmed;
        furi_check(state.parsed_host[0] != '\0' && state.parsed_port > 0U);
    }
    return 0;
}
