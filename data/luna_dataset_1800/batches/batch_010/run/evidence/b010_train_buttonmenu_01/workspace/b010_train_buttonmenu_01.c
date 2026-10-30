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

typedef struct { AppSignal signal; int32_t action; InputType input; } DecisionState;
static void decision_action(void* context, int32_t index, InputType input) {
    DecisionState* state = context; state->action = index; state->input = input;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_buttonmenu_01_app(void* context) {
    UNUSED(context);
DecisionState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    uint8_t original = 3U, draft = 5U, committed = original;
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Review setting");
    button_menu_add_item(menu, "Apply", 101, decision_action, ButtonMenuItemTypeControl, &state);
    button_menu_add_item(menu, "Discard", 202, decision_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        if(state.action == 101) committed = draft; else if(state.action == 202) draft = original;
        else furi_check(false);
    }
    furi_check(committed == original || state.action == 101); UNUSED(draft); button_menu_free(menu);
    return 0;
}
