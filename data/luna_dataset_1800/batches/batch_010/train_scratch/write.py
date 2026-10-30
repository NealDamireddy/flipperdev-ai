import json
import re
from pathlib import Path

ROOT = Path('data/luna_dataset_1800')
OUT = Path(__file__).parents[1] / 'train_candidates.jsonl'
REG = json.loads((ROOT / 'family_registry.json').read_text())
FAMILIES = {f['family']: f for f in REG['families'] if f['split'] == 'train'}
MANIFEST = {r['source_path']: r for r in map(json.loads, Path('data/corpus/manifest.jsonl').read_text().splitlines())}
SESSION = '01a1894c-a0f5-72f0-a65a-ce26afdba55a'
HOST_PATHS = {
    'applications/services/gui/view_holder.h', 'applications/services/gui/view_holder.c',
    'applications/services/gui/gui.h', 'applications/services/gui/gui.c',
    'furi/core/thread.h', 'furi/core/thread.c', 'furi/core/record.h', 'furi/core/record.c',
}
FAMILY_SHORT = {
    'gui_submenu_selection': 'submenu', 'gui_variable_item_settings': 'varitem',
    'gui_text_input_validation': 'textinput', 'gui_byte_input_buffer_editing': 'byteinput',
    'gui_button_menu_actions': 'buttonmenu', 'gui_widget_composition': 'widget',
    'gui_popup_feedback_lifecycle': 'popup',
}
HOST_HEADERS = ['#include <furi.h>', '#include <gui/gui.h>', '#include <gui/view_holder.h>']
HOST_CODE = r'''enum { APP_EVENT_BACK = 1U, APP_EVENT_CALLBACK = 2U };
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
'''

CASES = [
# submenu 1: two-stage import source selection
('gui_submenu_selection', 'Import source selection routes to a second menu after callback',
 'Build a two-stage import chooser: selecting Import or Restore in the first submenu must wake the app thread, detach that view, and route to a source submenu. Record the selected source ID before cleaning up.',
 'Submenu callback IDs are used as action values. Callback context survives the attached view and signals the app thread; the app detaches before creating the next phase. Both menus use unique IDs and static labels.',
 'applications/services/gui/modules/submenu.h',
 r'''typedef struct { AppSignal signal; uint32_t action; uint32_t source; } ImportState;
static void import_action(void* context, uint32_t index) {
    ImportState* state = context;
    state->action = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static void source_action(void* context, uint32_t index) {
    ImportState* state = context;
    state->source = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    ImportState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    Submenu* menu = submenu_alloc();
    submenu_set_header(menu, "Data task");
    submenu_add_item(menu, "Import", 10U, import_action, &state);
    submenu_add_item(menu, "Restore", 20U, import_action, &state);
    uint32_t flags = display_until_event(submenu_get_view(menu), &state.signal.thread_id);
    submenu_free(menu);
    if(flags & APP_EVENT_BACK) return 0;
    furi_check(state.action == 10U || state.action == 20U);
    Submenu* sources = submenu_alloc();
    submenu_set_header(sources, state.action == 10U ? "Import source" : "Restore source");
    submenu_add_item(sources, "Internal", 31U, source_action, &state);
    submenu_add_item(sources, "Removable", 32U, source_action, &state);
    flags = display_until_event(submenu_get_view(sources), &state.signal.thread_id);
    submenu_free(sources);
    if(flags & APP_EVENT_CALLBACK) furi_check(state.source == 31U || state.source == 32U);'''),
# submenu 2: short vs long handling
('gui_submenu_selection', 'Extended submenu press type chooses operation or help state',
 'Create an extended-callback submenu where a short press records a selected operation and a long press records a help request for that same action. Wake the app thread and branch on the captured callback type after detachment.',
 'The pinned extended callback receives both `InputType` and item ID. The callback stores both; the app thread distinguishes only source-defined `InputTypeShort` and `InputTypeLong` and does not claim either input occurred during authoring.',
 'applications/services/gui/modules/submenu.h',
 r'''typedef struct { AppSignal signal; uint32_t item; InputType input; bool help; } ExtendedState;
static void extended_action(void* context, InputType input, uint32_t index) {
    ExtendedState* state = context;
    if(input != InputTypeShort && input != InputTypeLong) return;
    state->item = index;
    state->input = input;
    state->help = input == InputTypeLong;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    ExtendedState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    Submenu* menu = submenu_alloc();
    submenu_set_header(menu, "Operation");
    submenu_add_item_ex(menu, "Read profile", 41U, extended_action, &state);
    uint32_t flags = display_until_event(submenu_get_view(menu), &state.signal.thread_id);
    submenu_free(menu);
    if(flags & APP_EVENT_CALLBACK) {
        furi_check(state.item == 41U);
        furi_check(state.input == InputTypeShort || state.input == InputTypeLong);
        if(state.help) state.item = 0U;
    }'''),
# submenu 3 dependent stage, unique IDs and reset semantics
('gui_submenu_selection', 'Profile choice rebuilds a dependent operation menu',
 'After a profile callback selects one of two profiles, detach the first menu and build a profile-specific submenu containing only the supported operation choices. Store the profile and operation IDs separately.',
 'The callback carries a caller-assigned ID, and each phase has disjoint IDs. The dependent operation set is constructed only after the selected profile has been recorded on the app thread.',
 'applications/services/gui/modules/submenu.h',
 r'''typedef struct { AppSignal signal; uint32_t profile; uint32_t operation; } ProfileState;
static void profile_action(void* context, uint32_t index) {
    ProfileState* state = context; state->profile = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static void operation_action(void* context, uint32_t index) {
    ProfileState* state = context; state->operation = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    ProfileState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Submenu* profiles = submenu_alloc(); submenu_set_header(profiles, "Profile");
    submenu_add_item(profiles, "Compact", 51U, profile_action, &state);
    submenu_add_item(profiles, "Archive", 52U, profile_action, &state);
    uint32_t flags = display_until_event(submenu_get_view(profiles), &state.signal.thread_id);
    submenu_free(profiles);
    if(flags & APP_EVENT_BACK) return 0;
    furi_check(state.profile == 51U || state.profile == 52U);
    Submenu* operations = submenu_alloc();
    submenu_set_header(operations, state.profile == 51U ? "Compact tasks" : "Archive tasks");
    submenu_add_item(operations, state.profile == 51U ? "Quick export" : "Verify archive", 61U, operation_action, &state);
    uint32_t next = display_until_event(submenu_get_view(operations), &state.signal.thread_id);
    submenu_free(operations);
    if(next & APP_EVENT_CALLBACK) furi_check(state.operation == 61U);'''),
# variable 1 staged settings and enter callback
('gui_variable_item_settings', 'Enter commits a staged radio configuration as one record',
 'Use a VariableItemList with editable channel and power rows. Change callbacks update a draft record and labels; an Enter callback signals Apply only after the user confirms. Commit the draft only after detaching the settings view.',
 'Variable-item change callbacks receive the changed item, while the list enter callback receives the selected position. Separate contexts map each item to its value field; the app commits the draft only on the source-defined enter callback.',
 'applications/services/gui/modules/variable_item_list.h',
 r'''typedef struct { uint8_t channel; uint8_t power; } RadioDraft;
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
}''',
 r'''    RadioDraft original = {1U, 2U};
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
    variable_item_list_free(list);'''),
# variable 2 dependent range/count
('gui_variable_item_settings', 'Mode change shrinks the dependent channel range with explicit index clamp',
 'Build a mode and channel list where switching to narrow mode reduces the channel choices. On the app thread after a mode-change event, clamp the dependent current index before setting its smaller value count, update its text, and reattach the list.',
 'The module does not promise index clamping when the count shrinks. The code handles the dependent item on the app thread after detaching, clamps to the new valid range, and writes a matching display string before the next attachment.',
 'applications/services/gui/modules/variable_item_list.h',
 r'''typedef struct { AppSignal signal; uint8_t mode; } ModeState;
typedef struct { ModeState* state; bool mode_item; } ModeContext;
static void mode_changed(VariableItem* item) {
    ModeContext* context = variable_item_get_context(item);
    if(context->mode_item) { context->state->mode = variable_item_get_current_value_index(item); notify_app(context->state->signal.thread_id, APP_EVENT_CALLBACK); }
}''',
 r'''    ModeState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ModeContext mode_context = {&state, true}, channel_context = {&state, false};
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* mode = variable_item_list_add(list, "Mode", 2U, mode_changed, &mode_context);
    VariableItem* channel = variable_item_list_add(list, "Channel", 8U, mode_changed, &channel_context);
    variable_item_set_current_value_index(channel, 7U);
    variable_item_set_current_value_text(mode, "Wide"); variable_item_set_current_value_text(channel, "7");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        uint8_t count = state.mode == 0U ? 8U : 3U;
        uint8_t index = variable_item_get_current_value_index(channel);
        if(index >= count) { index = count - 1U; variable_item_set_current_value_index(channel, index); }
        variable_item_set_values_count(channel, count);
        static const char* const wide[] = {"0","1","2","3","4","5","6","7"};
        static const char* const narrow[] = {"1","6","11"};
        variable_item_set_current_value_text(channel, state.mode == 0U ? wide[index] : narrow[index]);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);'''),
# variable 3 prerequisite/lock and action enter
('gui_variable_item_settings', 'Prerequisite mode unlocks advanced setting and retains lock explanation',
 'A prerequisite item controls an advanced item. When the prerequisite callback signals a mode transition, detach the list, update the advanced item lock state and preserve its explanation for later relocking, then reattach.',
 'The pinned API documents that unlocking with a null explanation retains the previous message and relocking with null reuses it. The state transition is performed by the app after detaching, not concurrently in the GUI callback.',
 'applications/services/gui/modules/variable_item_list.h',
 r'''typedef struct { AppSignal signal; bool advanced; } AccessState;
static void access_changed(VariableItem* item) {
    AccessState* state = variable_item_get_context(item);
    state->advanced = variable_item_get_current_value_index(item) != 0U;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    AccessState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* prerequisite = variable_item_list_add(list, "Advanced mode", 2U, access_changed, &state);
    VariableItem* detail = variable_item_list_add(list, "Detail level", 3U, NULL, NULL);
    variable_item_set_current_value_text(prerequisite, "Off");
    variable_item_set_locked(detail, true, "Enable advanced mode first");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        if(state.advanced) variable_item_set_locked(detail, false, NULL);
        else variable_item_set_locked(detail, true, NULL);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);'''),
# text 1 validation and parse code
('gui_text_input_validation', 'Validated device code is parsed into type and sequence fields',
 'Collect a fixed-width device code, reject malformed characters with a validator error, and on a successful result callback split the value into a type prefix and decimal sequence. The app handles the completion signal after the attached view has detached.',
 'The validator signature and TextInput result callback are source-defined. The code uses a caller-owned buffer and context that outlive attachment, validates before accepting, then parses only after result notification and checks the expected fixed length before indexing.',
 'applications/services/gui/modules/text_input.h',
 r'''typedef struct { AppSignal signal; bool accepted; } CodeState;
static bool device_code_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    size_t length = strlen(text);
    bool valid = length == 6U && text[0] >= 'A' && text[0] <= 'Z';
    for(size_t i = 1U; valid && i < length; i++) valid = text[i] >= '0' && text[i] <= '9';
    if(!valid) furi_string_set_str(error, "Use one letter and five digits");
    return valid;
}
static void code_result(void* context) { CodeState* state = context; state->accepted = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    CodeState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    char buffer[7] = ""; TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Device code"); text_input_set_minimum_length(input, 6U);
    text_input_set_validator(input, device_code_validator, &state);
    text_input_set_result_callback(input, code_result, &state, buffer, sizeof(buffer), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.accepted) {
        furi_check(strlen(buffer) == 6U);
        uint8_t prefix = (uint8_t)buffer[0]; uint32_t sequence = 0U;
        for(size_t i = 1U; i < 6U; i++) sequence = sequence * 10U + (uint32_t)(buffer[i] - '0');
        furi_check(prefix >= 'A' && prefix <= 'Z'); UNUSED(sequence);
    }
    text_input_free(input);'''),
# text 2 storage-safe basename entry with illegal-symbol keyboard
('gui_text_input_validation', 'Filename entry enables illegal-symbol keys but rejects unsafe basename characters',
 'Collect a bounded storage basename, enable TextInput’s illegal-symbol keyboard, and reject separators, reserved punctuation, or control characters in a custom validator. On accepted result, publish the basename only after app-thread wakeup and view detachment.',
 'TextInput exposes a source-defined illegal-symbol keyboard toggle and validator. The callback receives caller-owned state and FuriString error storage; its result handler signals the app thread. The app retains the bounded destination until after detachment.',
 'applications/services/gui/modules/text_input.h',
 r'''typedef struct { AppSignal signal; bool accepted; } FilenameState;
static bool basename_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context); bool valid = text[0] != '\0';
    const char* forbidden = "<>:\"/\\|?*";
    for(const unsigned char* p = (const unsigned char*)text; *p; p++) {
        if(*p < 0x20U || strchr(forbidden, (int)*p) != NULL) valid = false;
    }
    if(!valid) furi_string_set_str(error, "Use a non-empty safe name");
    return valid;
}
static void filename_result(void* context) { FilenameState* state = context; state->accepted = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    FilenameState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    char basename[32] = ""; TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "File name"); text_input_set_minimum_length(input, 1U);
    text_input_show_illegal_symbols(input, true);
    text_input_set_validator(input, basename_validator, &state);
    text_input_set_result_callback(input, filename_result, &state, basename, sizeof(basename), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.accepted) {
        size_t length = strlen(basename);
        furi_check(length > 0U && length < sizeof(basename));
    }
    text_input_free(input);'''),
# text 3 endpoint host:port parse and confirm
('gui_text_input_validation', 'Endpoint entry parses a bounded host and port before confirmation state',
 'Accept a bounded `host:port` string, validate that it contains one separator and decimal port digits, then parse the port with overflow checks and store parsed fields before the app enters its confirmation state.',
 'The validator rejects malformed text using the supplied FuriString error. The result buffer is caller-owned and stays alive through view detachment; parsing checks the separator and each digit before accumulating into a bounded integer.',
 'applications/services/gui/modules/text_input.h',
 r'''typedef struct { AppSignal signal; bool complete; } EndpointState;
static bool endpoint_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context); const char* colon = strchr(text, ':'); bool valid = colon && colon != text && colon[1] != '\0' && strchr(colon + 1, ':') == NULL;
    uint32_t port = 0U;
    if(valid) {
        for(const char* p = colon + 1; *p; p++) {
            if(*p < '0' || *p > '9') { valid = false; break; }
            uint32_t digit = (uint32_t)(*p - '0');
            if(port > (65535U - digit) / 10U) { valid = false; break; }
            port = port * 10U + digit;
        }
        if(port == 0U) valid = false;
    }
    if(!valid) furi_string_set_str(error, "Expected host:port with port 1-65535");
    return valid;
}
static void endpoint_result(void* context) { EndpointState* state = context; state->complete = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    EndpointState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    char endpoint[48] = ""; TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Host and port"); text_input_set_minimum_length(input, 3U);
    text_input_set_validator(input, endpoint_validator, &state);
    text_input_set_result_callback(input, endpoint_result, &state, endpoint, sizeof(endpoint), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.complete) {
        char* colon = strchr(endpoint, ':'); furi_check(colon != NULL); *colon = '\0';
        uint32_t port = 0U;
        for(const char* p = colon + 1; *p; p++) { uint32_t digit = (uint32_t)(*p - '0'); furi_check(port <= (65535U - digit) / 10U); port = port * 10U + digit; }
        furi_check(port > 0U && port <= 65535U && strlen(endpoint) > 0U);
    }
    text_input_free(input);'''),
# byte 1 validate fixed-format record on save
('gui_byte_input_buffer_editing', 'Save callback validates a fixed versioned record before commit',
 'Edit a four-byte record with ByteInput. On save, detach first, then accept only the expected magic byte and supported version; changed callback records dirty state without prematurely ending the edit session.',
 'ByteInput exposes separate changed and save callbacks over caller-owned bytes. Change only marks the draft dirty; save signals the app thread. The caller validates the exact declared bytes after view detachment and copies only a supported record to committed state.',
 'applications/services/gui/modules/byte_input.h',
 r'''typedef struct { AppSignal signal; bool dirty; bool saved; } RecordState;
static void record_changed(void* context) { RecordState* state = context; state->dirty = true; }
static void record_saved(void* context) { RecordState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    RecordState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    uint8_t draft[4] = {0xD3U, 1U, 0U, 0U}; uint8_t committed[4] = {0};
    ByteInput* input = byte_input_alloc(); byte_input_set_header_text(input, "Record");
    byte_input_set_result_callback(input, record_saved, record_changed, &state, draft, (uint8_t)sizeof(draft));
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.saved) {
        if(draft[0] == 0xD3U && draft[1] == 1U) memcpy(committed, draft, sizeof(committed));
        else state.saved = false;
    }
    UNUSED(committed); UNUSED(state.dirty); byte_input_free(input);'''),
# byte 2 change derives checksum preview, save signal
('gui_byte_input_buffer_editing', 'Changed bytes maintain a derived checksum state that save independently verifies',
 'While editing a three-byte payload, recompute a rolling 8-bit sum in the change callback and retain the derived state. The save callback wakes the app thread; after detaching, copy the payload and independently recompute its checksum before commit.',
 'Changed and save callback contracts are distinct. The callback reads only the configured three-byte caller-owned buffer. The app copies bytes after detachment and independently recomputes the checksum before commit; this does not claim the module displays the derived value.',
 'applications/services/gui/modules/byte_input.h',
 r'''typedef struct { AppSignal signal; uint8_t* bytes; uint8_t sum; bool saved; } PreviewState;
static void preview_changed(void* context) { PreviewState* state = context; state->sum = (uint8_t)(state->bytes[0] + state->bytes[1] + state->bytes[2]); }
static void preview_saved(void* context) { PreviewState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    uint8_t payload[3] = {2U, 4U, 8U}; uint8_t committed[4] = {0};
    PreviewState state = {0}; state.signal.thread_id = furi_thread_get_current_id(); state.bytes = payload; state.sum = (uint8_t)(payload[0] + payload[1] + payload[2]);
    ByteInput* input = byte_input_alloc(); byte_input_set_result_callback(input, preview_saved, preview_changed, &state, payload, 3U);
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if((flags & APP_EVENT_CALLBACK) && state.saved) {
        uint8_t sum = (uint8_t)(payload[0] + payload[1] + payload[2]);
        furi_check(sum == state.sum); memcpy(committed, payload, 3U); committed[3] = sum;
    }
    UNUSED(committed); byte_input_free(input);'''),
# byte 3 cancellation rollback on back vs save
('gui_byte_input_buffer_editing', 'Back cancels byte edits and restores the caller draft; save commits it',
 'Maintain original and draft byte arrays. A save callback signals commit; a back event means cancel. Detach ByteInput before either decision, copy draft to committed only on save, and restore draft from original on cancel.',
 'The app owns both fixed-size arrays and ByteInput edits only the draft pointer. Callback state lives through attachment. Back and save are distinct host event bits, and cleanup happens after the view is detached.',
 'applications/services/gui/modules/byte_input.h',
 r'''typedef struct { AppSignal signal; bool saved; } TransactionState;
static void transaction_save(void* context) { TransactionState* state = context; state->saved = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
static void transaction_changed(void* context) { UNUSED(context); }''',
 r'''    const uint8_t original[3] = {9U, 1U, 7U}; uint8_t draft[3]; uint8_t committed[3] = {0};
    memcpy(draft, original, sizeof(draft));
    TransactionState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ByteInput* input = byte_input_alloc(); byte_input_set_result_callback(input, transaction_save, transaction_changed, &state, draft, 3U);
    uint32_t flags = display_until_event(byte_input_get_view(input), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) memcpy(committed, draft, sizeof(committed));
    else memcpy(draft, original, sizeof(draft));
    furi_check(memcmp(draft, original, sizeof(draft)) == 0 || state.saved);
    byte_input_free(input);'''),
# button menu 1 transaction
('gui_button_menu_actions', 'Apply and discard menu actions commit or restore a configuration draft',
 'Present Apply and Discard actions with stable IDs. The callback stores the selected action and wakes the app thread. After detaching the menu, commit the draft on Apply or restore its saved value on Discard.',
 'ButtonMenu callback provides the configured item ID and input type. The app compares IDs, not insertion positions, and changes application state after ViewHolder has detached the menu.',
 'applications/services/gui/modules/button_menu.h',
 r'''typedef struct { AppSignal signal; int32_t action; InputType input; } DecisionState;
static void decision_action(void* context, int32_t index, InputType input) {
    DecisionState* state = context; state->action = index; state->input = input;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    DecisionState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    uint8_t original = 3U, draft = 5U, committed = original;
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Review setting");
    button_menu_add_item(menu, "Apply", 101, decision_action, ButtonMenuItemTypeControl, &state);
    button_menu_add_item(menu, "Discard", 202, decision_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        if(state.action == 101) committed = draft; else if(state.action == 202) draft = original;
        else furi_check(false);
    }
    furi_check(committed == original || state.action == 101); UNUSED(draft); button_menu_free(menu);'''),
# button menu 2 selection first then second operation phase
('gui_button_menu_actions', 'Selected storage target determines a second action menu',
 'Use a first ButtonMenu to choose a storage target, then detach and reset/repopulate the same model with actions appropriate to that target. Preserve the target and final action as separate callback values.',
 'ButtonMenu reset clears old entries. Each phase is attached only after its callback has returned to the app thread, and callback IDs remain distinct from row positions. Static labels and callback state outlive both phases.',
 'applications/services/gui/modules/button_menu.h',
 r'''typedef struct { AppSignal signal; int32_t target; int32_t action; } TargetState;
static void target_action(void* context, int32_t index, InputType type) { UNUSED(type); TargetState* state = context; state->target = index; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
static void final_action(void* context, int32_t index, InputType type) { UNUSED(type); TargetState* state = context; state->action = index; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    TargetState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Target");
    button_menu_add_item(menu, "Local", 11, target_action, ButtonMenuItemTypeCommon, &state);
    button_menu_add_item(menu, "Removable", 12, target_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_BACK) { button_menu_free(menu); return 0; }
    furi_check(state.target == 11 || state.target == 12);
    button_menu_reset(menu); button_menu_set_header(menu, state.target == 11 ? "Local action" : "Removable action");
    button_menu_add_item(menu, "Inspect", 21, final_action, ButtonMenuItemTypeCommon, &state);
    if(state.target == 11) button_menu_add_item(menu, "Format", 22, final_action, ButtonMenuItemTypeControl, &state);
    flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) furi_check(state.action == 21 || (state.target == 11 && state.action == 22));
    button_menu_free(menu);'''),
# button menu 3 require a complete common-button press/release pair before arming a destructive route
('gui_button_menu_actions', 'Common action waits for a paired press and release before marking destructive intent',
 'Create one common ButtonMenu action for a destructive maintenance operation. Record the source-defined Press callback without waking the app; only a matching Release callback may signal the app thread and mark the operation armed. Reject an unmatched or wrong-ID event.',
 'The pinned implementation invokes Common item callbacks for `InputTypePress` and `InputTypeRelease`, while Control items are invoked on Short. The context remains alive through detachment, and this scenario uses the paired common-button contract as an intentional hold-to-confirm gate.',
 'applications/services/gui/modules/button_menu.h',
 r'''typedef struct { AppSignal signal; int32_t id; bool pressed; bool released; bool invalid; } HoldState;
static void hold_action(void* context, int32_t index, InputType type) {
    HoldState* state = context;
    if(index != 701) { state->invalid = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); return; }
    if(type == InputTypePress) state->pressed = true;
    else if(type == InputTypeRelease) {
        state->released = true;
        if(!state->pressed) state->invalid = true;
        notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
    }
    state->id = index;
}''',
 r'''    HoldState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    ButtonMenu* menu = button_menu_alloc(); button_menu_set_header(menu, "Hold to confirm");
    button_menu_add_item(menu, "Erase cache", 701, hold_action, ButtonMenuItemTypeCommon, &state);
    uint32_t flags = display_until_event(button_menu_get_view(menu), &state.signal.thread_id);
    button_menu_free(menu);
    if(flags & APP_EVENT_CALLBACK) furi_check(!state.invalid && state.id == 701 && state.pressed && state.released);
    UNUSED(state.pressed);'''),
# widget 1 operation retry/continue
('gui_widget_composition', 'Retry and continue buttons drive a persistent operation state',
 'Create a status Widget with Retry and Continue buttons. Their callbacks store the button result in caller state and signal the app thread; after detaching and freeing the widget, branch into retry or completion state.',
 'ButtonCallback receives `GuiButtonType`, `InputType`, and context. The context outlives attachment; app control flow consumes the button result only after the host has detached the view.',
 'applications/services/gui/modules/widget.h',
 r'''typedef struct { AppSignal signal; GuiButtonType result; InputType input; bool chosen; } OperationState;
static void operation_button(GuiButtonType result, InputType input, void* context) {
    OperationState* state = context; state->result = result; state->input = input; state->chosen = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    OperationState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Widget* widget = widget_alloc();
    widget_add_string_multiline_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Transfer paused");
    widget_add_button_element(widget, GuiButtonTypeLeft, "Retry", operation_button, &state);
    widget_add_button_element(widget, GuiButtonTypeRight, "Continue", operation_button, &state);
    uint32_t flags = display_until_event(widget_get_view(widget), &state.signal.thread_id);
    widget_free(widget);
    if(flags & APP_EVENT_CALLBACK) { furi_check(state.chosen); furi_check(state.result == GuiButtonTypeLeft || state.result == GuiButtonTypeRight); }
    UNUSED(state.input);'''),
# widget 2 bounded stepper with app-thread state transitions
('gui_widget_composition', 'Widget stepper adjusts a bounded threshold until explicit apply',
 'Build a widget-based threshold stepper with decrement, increment, and apply buttons. Each callback wakes the app thread; after detaching and freeing the widget, update the bounded draft, rebuild its copied summary text, and stop only when Apply is selected.',
 'The callback returns a GuiButtonType and signals the app thread. Each view is detached before freeing its widget, and the next summary string is formatted on the app thread before being copied into a fresh widget. Bounds are checked before changing the draft.',
 'applications/services/gui/modules/widget.h',
 r'''typedef struct { AppSignal signal; GuiButtonType selected; bool chosen; int32_t value; bool applied; } StepperState;
static void stepper_button(GuiButtonType result, InputType input, void* context) {
    UNUSED(input); StepperState* state = context; state->selected = result; state->chosen = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    StepperState state = {0}; state.signal.thread_id = furi_thread_get_current_id(); state.value = 4;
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
    if(state.applied) furi_check(state.value >= 0 && state.value <= 9);'''),

# widget 3 rebuild after action, use response code
('gui_widget_composition', 'Acknowledgment callback wakes app thread to rebuild the operation summary',
 'Use one Widget for a running-job state and an acknowledgment button. Its callback signals the app thread; the app detaches and frees that widget, updates its persistent job model, then creates a completion-summary Widget.',
 'Widget owns elements and must be detached before free. Callback context remains live until the event is consumed. The second widget is built on the app thread after callback signaling, not while GUI is drawing.',
 'applications/services/gui/modules/widget.h',
 r'''typedef struct { AppSignal signal; bool acknowledged; } JobState;
static void acknowledge_button(GuiButtonType result, InputType type, void* context) {
    UNUSED(result); UNUSED(type); JobState* state = context; state->acknowledged = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}''',
 r'''    JobState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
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
    }'''),
# popup 1 cause agnostic automatic dismissal transition
('gui_popup_feedback_lifecycle', 'Popup callback advances to a cause-agnostic next workflow stage',
 'Configure a timed completion popup whose callback signals the app thread with only a generic closed event. After detachment and cleanup, advance to the same follow-up stage without distinguishing timeout from short-key dismissal.',
 'PopupCallback has no cause argument and source states it comes from the GUI thread. The callback sets a generic state and wakes the app; all borrowed strings and context remain alive until detach and free.',
 'applications/services/gui/modules/popup.h',
 r'''typedef struct { AppSignal signal; bool closed; uint8_t stage; } PopupState;
static void popup_closed(void* context) { PopupState* state = context; state->closed = true; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    PopupState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Popup* popup = popup_alloc();
    popup_set_header(popup, "Transfer", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Complete", 64U, 28U, AlignCenter, AlignTop);
    popup_set_context(popup, &state); popup_set_callback(popup, popup_closed);
    popup_set_timeout(popup, 1200U); popup_enable_timeout(popup);
    uint32_t flags = display_until_event(popup_get_view(popup), &state.signal.thread_id);
    popup_free(popup);
    if((flags & APP_EVENT_CALLBACK) && state.closed) { state.closed = false; state.stage = 1U; }
    furi_check(state.stage == 1U || (flags & APP_EVENT_BACK));'''),
# popup 2 reset/reuse sequential workflow state
('gui_popup_feedback_lifecycle', 'Sequential notices reuse popup only after detach and reset',
 'Show a first status notice, wait for its generic callback, detach and reset the popup, then bind a second notice/context and wait again. Each callback merely records closed; the app advances by sequence stage, not dismissal cause.',
 'Popup reset clears callback/context and timeout state. Borrowed texts are static; each context stays live until its display returns. The code detaches before reset and never attributes the callback to key versus timer.',
 'applications/services/gui/modules/popup.h',
 r'''typedef struct { AppSignal signal; uint8_t closed_count; } NoticeState;
static void notice_closed(void* context) { NoticeState* state = context; state->closed_count++; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }''',
 r'''    NoticeState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Popup* popup = popup_alloc(); popup_set_text(popup, "Scanning", 64U, 24U, AlignCenter, AlignCenter);
    popup_set_context(popup, &state); popup_set_callback(popup, notice_closed); popup_set_timeout(popup, 900U); popup_enable_timeout(popup);
    uint32_t flags = display_until_event(popup_get_view(popup), &state.signal.thread_id);
    if(flags & APP_EVENT_BACK) { popup_free(popup); return 0; }
    furi_check(state.closed_count == 1U); popup_reset(popup);
    popup_set_header(popup, "Index", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Ready", 64U, 26U, AlignCenter, AlignTop);
    popup_set_context(popup, &state); popup_set_callback(popup, notice_closed); popup_disable_timeout(popup);
    flags = display_until_event(popup_get_view(popup), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) furi_check(state.closed_count == 2U);
    popup_free(popup);'''),
]

rows = []
counts = {fam: 0 for fam in FAMILY_SHORT}
for family, scenario, prompt, rationale, module_header, callbacks, body in CASES:
    counts[family] += 1
    cid = f"b010_train_{FAMILY_SHORT[family]}_{counts[family]:02}"
    source_paths = sorted(set(FAMILIES[family]['sources']) | HOST_PATHS)
    meta = [MANIFEST[p] for p in source_paths]
    include_header = '#include <' + module_header.replace('applications/services/gui/modules/', 'gui/modules/') + '>'
    extras = '#include <string.h>\n#include <stdint.h>\n' if family in ('gui_text_input_validation', 'gui_byte_input_buffer_editing') else '#include <stdint.h>\n'
    if cid == 'b010_train_widget_02': extras += '#include <stdio.h>\n'
    code = '\n'.join(HOST_HEADERS + [include_header, extras.rstrip()]) + '\n\n' + HOST_CODE + '\n' + callbacks + '\n' + f'int32_t {cid}_app(void* context) {{\n    UNUSED(context);\n' + body.strip() + '\n    return 0;\n}\n'
    famfile = f'''App(
    appid="{cid}",
    name="{cid} GUI Workflow",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="{cid}_app",
    stack_size=4096,
    fap_category="Examples",
)
'''
    seed = {
        'candidate_id': cid, 'bucket': 'B', 'task_category': 'native_app_synthesis', 'task_family': family,
        'origin_type': 'pinned_corpus', 'source_repo': 'Momentum-Firmware', 'repo_key': 'momentum',
        'source_paths': source_paths, 'git_commit': meta[0]['git_commit'],
        'git_blob_shas': {p: MANIFEST[p]['git_blob_sha'] for p in source_paths},
        'sha256_hashes': {p: MANIFEST[p]['sha256'] for p in source_paths},
        'license': 'GPL-3.0', 'pin_version': meta[0]['pin_version'],
        'developer_prompt': prompt, 'architectural_explanation': rationale,
        'exact_answer_files': {'application.fam': famfile, cid + '.c': code}, 'initial_broken_files': {},
    }
    rows.append({'seed': seed, 'split': 'train', 'generator': {
        'model': 'gpt-6-luna', 'effort': 'medium', 'method': 'native_agent_authored', 'session_id': SESSION,
    }, 'scenario': scenario})

# Structural and API-surface preflight. Reviewer owns SDK compilation and acceptance.
if len(rows) != 20: raise RuntimeError(f'expected 20 authored cases, got {len(rows)}')
seen = set()
for row in rows:
    seed = row['seed']; cid = seed['candidate_id']; code = seed['exact_answer_files'][cid + '.c']
    if cid in seen: raise RuntimeError('duplicate candidate id ' + cid)
    seen.add(cid)
    if seed['license'] != 'GPL-3.0' or row['generator']['session_id'] != SESSION: raise RuntimeError('provenance error ' + cid)
    if set(seed['exact_answer_files']) != {'application.fam', cid + '.c'}: raise RuntimeError('incomplete app ' + cid)
    if code.count('#include') < 4: raise RuntimeError('missing module or host includes ' + cid)
    for line in code.splitlines():
        if line.startswith('#include') and not (line.startswith('#include <') or line.startswith('#include "')):
            raise RuntimeError('malformed include ' + cid + ': ' + line)
    functions = re.findall(r'\bstatic\s+(?:[\w*]+\s+)+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{', code)
    for name in functions:
        if len(re.findall(r'\b' + re.escape(name) + r'\b', code)) < 2:
            raise RuntimeError(f'unused static function {name} in {cid}')
    if 'FuriFlagError' not in code or code.index('(flags & FuriFlagError)') > code.index('(flags & (APP_EVENT_BACK | APP_EVENT_CALLBACK))'):
        raise RuntimeError('wait errors are not checked before event flags in ' + cid)
    if code.index('view_holder_set_view(holder, NULL);') > code.index('view_holder_free(holder);'):
        raise RuntimeError('host does not detach before freeing holder in ' + cid)
    if seed['task_family'] == 'gui_popup_feedback_lifecycle':
        text = seed['developer_prompt'] + seed['architectural_explanation'] + row['scenario']
        if 'infer whether a callback' in text.lower() or 'callback distinguishes timeout' in text.lower():
            raise RuntimeError('popup callback cause inference in ' + cid)
OUT.write_text(''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows))
print('wrote', len(rows), 'candidates', counts)
