#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/widget.h>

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

static void widget_action(void* context, InputType input) { bool* acknowledged = context; UNUSED(input); *acknowledged = true; }

int32_t b008_train_widget_02_app(void* context) {
    UNUSED(context);
Widget* widget = widget_alloc();
    widget_add_string_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Waiting for peer");
    widget_add_text_scroll_element(widget, 4U, 25U, 120U, 20U, "retry in 5s\ncheck connection");
    widget_reset(widget);
    widget_add_string_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Peer connected");
    widget_add_string_multiline_element(widget, 4U, 27U, AlignLeft, AlignTop, FontSecondary, "Session is ready");
    display_until_back(widget_get_view(widget));
    widget_free(widget);
    return 0;
}
