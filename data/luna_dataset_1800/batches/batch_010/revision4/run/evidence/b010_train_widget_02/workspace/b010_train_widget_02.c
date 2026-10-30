#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/widget.h>
#include <stdint.h>
#include <stdio.h>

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

typedef struct { AppSignal signal; GuiButtonType selected; bool chosen; int32_t value; bool applied; } StepperState;
static void stepper_button(GuiButtonType result, InputType input, void* context) {
    UNUSED(input); StepperState* state = context; state->selected = result; state->chosen = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_widget_02_app(void* context) {
    UNUSED(context);
StepperState state = {0}; state.signal.thread_id = furi_thread_get_current_id(); state.value = 4;
    uint32_t flags = 0U;
    while(!state.applied) {
        char summary[40]; snprintf(summary, sizeof(summary), "Threshold: %ld", (long)state.value);
        Widget* widget = widget_alloc();
        widget_add_string_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, summary);
        widget_add_button_element(widget, GuiButtonTypeLeft, "-", stepper_button, &state);
        widget_add_button_element(widget, GuiButtonTypeRight, "+", stepper_button, &state);
        widget_add_button_element(widget, GuiButtonTypeCenter, "Apply", stepper_button, &state);
        flags = display_until_event(widget_get_view(widget), &state.signal.thread_id);
        widget_free(widget);
        if(flags & APP_EVENT_BACK) break;
        furi_check((flags & APP_EVENT_CALLBACK) && state.chosen);
        state.chosen = false;
        if(state.selected == GuiButtonTypeLeft && state.value > 0) state.value--;
        else if(state.selected == GuiButtonTypeRight && state.value < 9) state.value++;
        else if(state.selected == GuiButtonTypeCenter) state.applied = true;
        else furi_check(state.selected == GuiButtonTypeLeft || state.selected == GuiButtonTypeRight);
    }
    if(state.applied) furi_check(state.value >= 0 && state.value <= 9);
    return 0;
}
