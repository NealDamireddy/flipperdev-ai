#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/widget.h>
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

typedef struct { AppSignal signal; bool acknowledged; } JobState;
static void acknowledge_button(GuiButtonType result, InputType type, void* context) {
    UNUSED(result); UNUSED(type); JobState* state = context; state->acknowledged = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_widget_03_app(void* context) {
    UNUSED(context);
JobState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Widget* progress = widget_alloc();
    widget_add_string_element(progress, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Job 28 complete");
    widget_add_button_element(progress, GuiButtonTypeCenter, "Acknowledge", acknowledge_button, &state);
    uint32_t flags = display_until_event(widget_get_view(progress), &state.signal.thread_id);
    widget_free(progress);
    if(flags & APP_EVENT_CALLBACK && state.acknowledged) {
        Widget* summary = widget_alloc();
        widget_add_string_multiline_element(summary, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Job archived\n28 records");
        display_until_event(widget_get_view(summary), &state.signal.thread_id);
        widget_free(summary);
    }
    return 0;
}
