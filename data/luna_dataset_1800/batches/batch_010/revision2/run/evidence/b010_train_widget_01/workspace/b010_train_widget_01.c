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

typedef enum { TransferWaiting, TransferRetryScheduled, TransferContinued } TransferPhase;
typedef struct {
    AppSignal signal;
    GuiButtonType result;
    InputType input;
    bool chosen;
    uint32_t retry_count;
    TransferPhase phase;
} OperationState;
static void operation_button(GuiButtonType result, InputType input, void* context) {
    OperationState* state = context;
    if(input != InputTypeShort) return;
    state->result = result;
    state->input = input;
    state->chosen = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static Widget* build_transfer_widget(OperationState* state) {
    Widget* widget = widget_alloc();
    const char* message = state->phase == TransferRetryScheduled ?
        "Retry scheduled. Retry again or continue." : "Transfer paused. Retry or continue.";
    widget_add_string_multiline_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, message);
    widget_add_button_element(widget, GuiButtonTypeLeft, "Retry", operation_button, state);
    widget_add_button_element(widget, GuiButtonTypeRight, "Continue", operation_button, state);
    return widget;
}
int32_t b010_train_widget_01_app(void* context) {
    UNUSED(context);
    OperationState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    state.phase = TransferWaiting;
    bool leave = false;
    while(!leave && state.phase != TransferContinued) {
        state.chosen = false;
        Widget* widget = build_transfer_widget(&state);
        uint32_t flags = display_until_event(widget_get_view(widget), &state.signal.thread_id);
        widget_free(widget);
        if(flags & APP_EVENT_BACK) break;
        if(!(flags & APP_EVENT_CALLBACK) || !state.chosen || state.input != InputTypeShort) continue;
        if(state.result == GuiButtonTypeLeft) {
            state.retry_count++;
            state.phase = TransferRetryScheduled;
        } else if(state.result == GuiButtonTypeRight) {
            state.phase = TransferContinued;
            leave = true;
        }
    }
    return 0;
}
