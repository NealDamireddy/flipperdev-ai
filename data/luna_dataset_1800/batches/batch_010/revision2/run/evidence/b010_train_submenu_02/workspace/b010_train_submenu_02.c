#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/submenu.h>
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

typedef struct { AppSignal signal; uint32_t item; InputType input; bool help; } ExtendedState;
static void extended_action(void* context, InputType input, uint32_t index) {
    ExtendedState* state = context;
    if(input != InputTypeShort && input != InputTypeLong) return;
    state->item = index;
    state->input = input;
    state->help = input == InputTypeLong;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_submenu_02_app(void* context) {
    UNUSED(context);
ExtendedState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    Submenu* menu = submenu_alloc();
    submenu_set_header(menu, "Operation");
    submenu_add_item_ex(menu, "Read profile", 41U, extended_action, &state);
    uint32_t flags = display_until_event(submenu_get_view(menu), &state.signal.thread_id);
    submenu_free(menu);
    if(flags & APP_EVENT_CALLBACK) {
        furi_check(state.item == 41U);
        furi_check(state.input == InputTypeShort || state.input == InputTypeLong);
        if(state.help) state.item = 0U;
    }
    return 0;
}
