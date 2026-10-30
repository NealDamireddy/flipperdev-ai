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

typedef struct { AppSignal signal; int32_t target; int32_t action; } TargetState;
static void target_action(void* context, int32_t index, InputType type) { UNUSED(type); TargetState* state = context; state->target = index; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
static void final_action(void* context, int32_t index, InputType type) { UNUSED(type); TargetState* state = context; state->action = index; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_buttonmenu_02_app(void* context) {
    UNUSED(context);
TargetState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Target");
    button_menu_add_item(menu, "Local", 11, target_action, ButtonMenuItemTypeCommon, &state);
    button_menu_add_item(menu, "Removable", 12, target_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_BACK) { button_menu_free(menu); return 0; }
    furi_check(state.target == 11 || state.target == 12);
    button_menu_reset(menu); button_menu_set_header(menu, state.target == 11 ? "Local action" : "Removable action");
    button_menu_add_item(menu, "Inspect", 21, final_action, ButtonMenuItemTypeCommon, &state);
    if(state.target == 11) button_menu_add_item(menu, "Format", 22, final_action, ButtonMenuItemTypeControl, &state);
    flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) furi_check(state.action == 21 || (state.target == 11 && state.action == 22));
    button_menu_free(menu);
    return 0;
}
