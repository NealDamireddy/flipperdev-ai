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

typedef struct { uint8_t channel; uint8_t power; } RadioDraft;
typedef struct { RadioDraft* draft; uint8_t field; } RadioField;
typedef struct { AppSignal signal; RadioDraft draft; RadioDraft original; RadioDraft committed; bool apply; bool discard; } RadioState;
static void radio_changed(VariableItem* item) {
    RadioField* field = variable_item_get_context(item);
    uint8_t value = variable_item_get_current_value_index(item);
    if(field->field == 0U) field->draft->channel = value; else field->draft->power = value;
    const char* const choices[] = {"Low", "Mid", "High"};
    variable_item_set_current_value_text(item, choices[value]);
}
static void radio_enter(void* context, uint32_t index) {
    RadioState* state = context;
    if(index == 2U) { state->apply = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
    else if(index == 3U) { state->discard = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
}
int32_t b010_train_varitem_01_app(void* context) {
    UNUSED(context);
RadioDraft original = {1U, 2U};
    RadioState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    state.original = original; state.draft = original; state.committed = original;
    RadioField channel = {&state.draft, 0U}, power = {&state.draft, 1U};
    VariableItemList* list = variable_item_list_alloc(); variable_item_list_set_header(list, "Radio draft");
    VariableItem* channel_item = variable_item_list_add(list, "Channel", 3U, radio_changed, &channel);
    VariableItem* power_item = variable_item_list_add(list, "Power", 3U, radio_changed, &power);
    VariableItem* apply_item = variable_item_list_add(list, "Apply", 1U, NULL, NULL);
    VariableItem* discard_item = variable_item_list_add(list, "Discard", 1U, NULL, NULL);
    static const char* const choices[] = {"Low", "Mid", "High"};
    variable_item_set_current_value_index(channel_item, state.draft.channel);
    variable_item_set_current_value_index(power_item, state.draft.power);
    variable_item_set_current_value_text(channel_item, choices[state.draft.channel]);
    variable_item_set_current_value_text(power_item, choices[state.draft.power]);
    variable_item_set_current_value_text(apply_item, "Commit draft");
    variable_item_set_current_value_text(discard_item, "Restore saved");
    variable_item_list_set_enter_callback(list, radio_enter, &state);
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        furi_check(state.apply != state.discard);
        if(state.apply) state.committed = state.draft; else state.draft = state.original;
    }
    variable_item_list_free(list);
    return 0;
}
