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

typedef struct { AppSignal signal; uint8_t mode; } ModeState;
typedef struct { ModeState* state; bool mode_item; } ModeContext;
static void mode_changed(VariableItem* item) {
    ModeContext* context = variable_item_get_context(item);
    if(context->mode_item) {
        context->state->mode = variable_item_get_current_value_index(item);
        notify_app(context->state->signal.thread_id, APP_EVENT_CALLBACK);
    }
}
int32_t b010_train_varitem_02_app(void* context) {
    UNUSED(context);
    ModeState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    ModeContext mode_context = {&state, true};
    ModeContext channel_context = {&state, false};
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* mode = variable_item_list_add(list, "Mode", 2U, mode_changed, &mode_context);
    VariableItem* channel = variable_item_list_add(list, "Channel", 8U, mode_changed, &channel_context);
    variable_item_set_current_value_index(channel, 7U);
    variable_item_set_current_value_text(mode, "Wide");
    variable_item_set_current_value_text(channel, "7");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        uint8_t count = state.mode == 0U ? 8U : 3U;
        uint8_t index = variable_item_get_current_value_index(channel);
        if(index >= count) {
            index = count - 1U;
            variable_item_set_current_value_index(channel, index);
        }
        variable_item_set_values_count(channel, count);
        static const char* const wide[] = {"0", "1", "2", "3", "4", "5", "6", "7"};
        static const char* const narrow[] = {"1", "6", "11"};
        variable_item_set_current_value_text(mode, state.mode == 0U ? "Wide" : "Narrow");
        variable_item_set_current_value_text(channel, state.mode == 0U ? wide[index] : narrow[index]);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);
    return 0;
}
