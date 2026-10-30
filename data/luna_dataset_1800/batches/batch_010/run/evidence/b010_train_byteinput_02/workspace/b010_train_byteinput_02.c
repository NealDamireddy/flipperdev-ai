#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/byte_input.h>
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

typedef struct { AppSignal signal; uint8_t* bytes; uint8_t sum; bool saved; } PreviewState;
static void preview_changed(void* context) { PreviewState* state = context; state->sum = (uint8_t)(state->bytes[0] + state->bytes[1] + state->bytes[2]); }
static void preview_saved(void* context) { PreviewState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_byteinput_02_app(void* context) {
    UNUSED(context);
uint8_t payload[3] = {2U, 4U, 8U}; uint8_t committed[4] = {0};
    PreviewState state = {0}; state.signal.thread_id = furi_thread_get_current_id(); state.bytes = payload; state.sum = (uint8_t)(payload[0] + payload[1] + payload[2]);
    ByteInput* input = byte_input_alloc(); byte_input_set_result_callback(input, preview_saved, preview_changed, &state, payload, 3U);
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.saved) {
        uint8_t sum = (uint8_t)(payload[0] + payload[1] + payload[2]);
        furi_check(sum == state.sum); memcpy(committed, payload, 3U); committed[3] = sum;
    }
    UNUSED(committed); byte_input_free(input);
    return 0;
}
