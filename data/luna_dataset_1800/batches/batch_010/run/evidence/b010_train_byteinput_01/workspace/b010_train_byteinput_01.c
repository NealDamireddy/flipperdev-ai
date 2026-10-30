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

typedef struct { AppSignal signal; bool dirty; bool saved; } RecordState;
static void record_changed(void* context) { RecordState* state = context; state->dirty = true; }
static void record_saved(void* context) { RecordState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_byteinput_01_app(void* context) {
    UNUSED(context);
RecordState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    uint8_t draft[4] = {0xD3U, 1U, 0U, 0U}; uint8_t committed[4] = {0};
    ByteInput* input = byte_input_alloc(); byte_input_set_header_text(input, "Record");
    byte_input_set_result_callback(input, record_saved, record_changed, &state, draft, (uint8_t)sizeof(draft));
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.saved) {
        if(draft[0] == 0xD3U && draft[1] == 1U) memcpy(committed, draft, sizeof(committed));
        else state.saved = false;
    }
    UNUSED(committed); UNUSED(state.dirty); byte_input_free(input);
    return 0;
}
