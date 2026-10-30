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

typedef struct { AppSignal signal; bool saved; } TransactionState;
static void transaction_save(void* context) { TransactionState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
static void transaction_changed(void* context) { UNUSED(context); }
int32_t b010_train_byteinput_03_app(void* context) {
    UNUSED(context);
const uint8_t original[3] = {9U, 1U, 7U}; uint8_t draft[3]; uint8_t committed[3] = {0};
    memcpy(draft, original, sizeof(draft));
    TransactionState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ByteInput* input = byte_input_alloc(); byte_input_set_result_callback(input, transaction_save, transaction_changed, &state, draft, 3U);
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) memcpy(committed, draft, sizeof(committed));
    else memcpy(draft, original, sizeof(draft));
    furi_check(memcmp(draft, original, sizeof(draft)) == 0 || state.saved);
    byte_input_free(input);
    return 0;
}
