#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/submenu.h>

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
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

static void submenu_action(void* context, uint32_t index) { UNUSED(context); UNUSED(index); }
static void submenu_action_ex(void* context, InputType type, uint32_t index) { UNUSED(context); UNUSED(type); UNUSED(index); }

int32_t b008_train_submenu_01_app(void* context) {
    UNUSED(context);
uint32_t selected_id = 20U;
    Submenu* menu = submenu_alloc();
    submenu_set_header(menu, "Export");
    submenu_add_item(menu, "Text", 10U, submenu_action, &selected_id);
    submenu_add_item(menu, "JSON", 20U, submenu_action, &selected_id);
    submenu_add_item(menu, "Cancel", 30U, submenu_action, &selected_id);
    submenu_set_selected_item(menu, selected_id);
    furi_check(submenu_get_selected_item(menu) == 20U);
    submenu_change_item_label(menu, 20U, "JSONL");
    submenu_remove_item(menu, 10U);
    submenu_set_selected_item(menu, 20U);
    furi_check(submenu_get_selected_item(menu) == 20U);
    display_until_back(submenu_get_view(menu));
    submenu_free(menu);
    return 0;
}
