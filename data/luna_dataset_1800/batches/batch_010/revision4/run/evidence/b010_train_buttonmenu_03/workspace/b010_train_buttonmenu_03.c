#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/button_menu.h>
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
    view_holder_set_back_callback(holder, back_callback, thread_id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    uint32_t flags = furi_thread_flags_wait(
        APP_EVENT_BACK | APP_EVENT_CALLBACK, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (APP_EVENT_BACK | APP_EVENT_CALLBACK)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}

typedef struct { AppSignal signal; int32_t id; bool pressed; bool released; bool invalid; } HoldState;
static void hold_action(void* context, int32_t index, InputType type) {
    HoldState* state = context;
    if(index != 701) { state->invalid = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); return; }
    if(type == InputTypePress) state->pressed = true;
    else if(type == InputTypeRelease) {
        state->released = true;
        if(!state->pressed) state->invalid = true;
        notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
    }
    state->id = index;
}
int32_t b010_train_buttonmenu_03_app(void* context) {
    UNUSED(context);
HoldState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Hold to confirm");
    button_menu_add_item(menu, "Erase cache", 701, hold_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    button_menu_free(menu);
    if(flags & APP_EVENT_CALLBACK) furi_check(!state.invalid && state.id == 701 && state.pressed && state.released);
    UNUSED(state.pressed);
    return 0;
}
