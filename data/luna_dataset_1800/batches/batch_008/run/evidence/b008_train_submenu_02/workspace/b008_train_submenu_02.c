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

int32_t b008_train_submenu_02_app(void* context) {
    UNUSED(context);
uint32_t action = 0U;
    Submenu* menu = submenu_alloc();
    submenu_add_lockable_item(menu, "Premium export", 71U, submenu_action, &action, true, "Choose a profile first");
    submenu_add_item(menu, "Choose profile", 72U, submenu_action, &action);
    submenu_set_selected_item(menu, 72U);
    furi_check(submenu_get_selected_item(menu) == 72U);
    display_until_back(submenu_get_view(menu));
    submenu_free(menu);
    return 0;
}
