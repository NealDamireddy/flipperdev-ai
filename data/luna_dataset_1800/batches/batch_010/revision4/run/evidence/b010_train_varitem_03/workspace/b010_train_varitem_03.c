#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/variable_item_list.h>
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

typedef struct { AppSignal signal; bool advanced; } AccessState;
static void access_changed(VariableItem* item) {
    AccessState* state = variable_item_get_context(item);
    state->advanced = variable_item_get_current_value_index(item) != 0U;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_varitem_03_app(void* context) {
    UNUSED(context);
    AccessState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* prerequisite = variable_item_list_add(list, "Advanced mode", 2U, access_changed, &state);
    VariableItem* detail = variable_item_list_add(list, "Detail level", 3U, NULL, NULL);
    variable_item_set_current_value_text(prerequisite, "Off");
    variable_item_set_locked(detail, true, "Enable advanced mode first");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        variable_item_set_current_value_text(prerequisite, state.advanced ? "On" : "Off");
        if(state.advanced) variable_item_set_locked(detail, false, NULL);
        else variable_item_set_locked(detail, true, NULL);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);
    return 0;
}
