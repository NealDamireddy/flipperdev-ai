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
    view_holder_set_back_callback(holder, exit_on_back, &thread_id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    uint32_t flags = furi_thread_flags_wait(1U, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { int32_t index; InputType input; } ButtonActionState;
static void button_action(void* context, int32_t index, InputType input) { if(context) { ButtonActionState* state = context; state->index = index; state->input = input; } }

int32_t b008_train_buttonmenu_02_app(void* context) {
    UNUSED(context);
ButtonActionState state = {0, InputTypeMAX};
    ButtonMenu* menu = button_menu_alloc();
    button_menu_add_item(menu, "Apply", 41, button_action, ButtonMenuItemTypeControl, &state);
    button_menu_add_item(menu, "Details", 42, button_action, ButtonMenuItemTypeCommon, &state);
    display_until_back(button_menu_get_view(menu));
    button_menu_free(menu);
    return 0;
}
