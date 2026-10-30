#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/variable_item_list.h>

static void exit_on_back(void* context) {
    FuriThreadId* thread_id = context;
    furi_thread_flags_set(*thread_id, 1U);
}

static void display_until_back(View* view) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    FuriThreadId thread_id = furi_thread_get_current_id();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, exit_on_back, &thread_id);
    uint32_t flags = furi_thread_flags_wait(1U, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { uint8_t value; } SettingContext;
static void setting_changed(VariableItem* item) { SettingContext* state = variable_item_get_context(item); state->value = variable_item_get_current_value_index(item); }

int32_t b008_train_varitem_01_app(void* context) {
    UNUSED(context);
    SettingContext rate_state = {0U};
    VariableItemList* list = variable_item_list_alloc();
    variable_item_list_set_header(list, "Radio");
    VariableItem* rate = variable_item_list_add(list, "Rate", 3U, setting_changed, &rate_state);
    variable_item_set_current_value_index(rate, 2U);
    variable_item_set_values_count(rate, 2U);
    if(variable_item_get_current_value_index(rate) >= 2U) variable_item_set_current_value_index(rate, 1U);
    furi_check(variable_item_get_current_value_index(rate) == 1U);
    variable_item_set_current_value_text(rate, "Fast");
    display_until_back(variable_item_list_get_view(list));
    variable_item_list_free(list);
    return 0;
}
