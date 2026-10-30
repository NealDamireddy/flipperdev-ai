#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/button_menu.h>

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

typedef struct { int32_t index; InputType input; } ButtonActionState;
static void button_action(void* context, int32_t index, InputType input) { if(context) { ButtonActionState* state = context; state->index = index; state->input = input; } }

int32_t b008_train_buttonmenu_03_app(void* context) {
    UNUSED(context);
ButtonMenu* menu = button_menu_alloc();
    button_menu_set_header(menu, "Import");
    button_menu_add_item(menu, "From file", 11, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_reset(menu);
    button_menu_set_header(menu, "Export");
    button_menu_add_item(menu, "To file", 21, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_add_item(menu, "To clipboard", 22, button_action, ButtonMenuItemTypeControl, NULL);
    button_menu_set_selected_item(menu, 22U);
    display_until_back(button_menu_get_view(menu));
    button_menu_free(menu);
    return 0;
}
