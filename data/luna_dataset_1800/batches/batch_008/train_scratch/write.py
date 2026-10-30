import json
from pathlib import Path
ROOT=Path('data/luna_dataset_1800'); REG=json.loads((ROOT/'family_registry.json').read_text())
FAMS={x['family']:x for x in REG['families'] if x['split']=='train'}
MAN={x['source_path']:x for x in map(json.loads,Path('data/corpus/manifest.jsonl').read_text().splitlines())}
SESSION='01a1894c-a0f5-72f0-a65a-ce26afdba55a'; OUT=Path(__file__).parents[1]/'train_candidates.jsonl'
HOST={'applications/services/gui/view_holder.h','applications/services/gui/view_holder.c','applications/services/gui/gui.h','applications/services/gui/gui.c','furi/core/thread.h','furi/core/thread.c','furi/core/record.h','furi/core/record.c'}
SHORT={'gui_submenu_selection':'submenu','gui_variable_item_settings':'varitem','gui_text_input_validation':'textinput','gui_byte_input_buffer_editing':'byteinput','gui_button_menu_actions':'buttonmenu','gui_widget_composition':'widget','gui_popup_feedback_lifecycle':'popup'}
counts={k:0 for k in SHORT}; rows=[]
HOST_CODE='''static void exit_on_back(void* context) {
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
'''
HOST_CODE_POPUP=HOST_CODE.replace(
    'furi_thread_flags_wait(1U, FuriFlagWaitAny, FuriWaitForever)',
    'furi_thread_flags_wait(1U | 2U, FuriFlagWaitAny, FuriWaitForever)',
).replace(
    'furi_check((flags & 1U) != 0U);',
    'furi_check((flags & (1U | 2U)) != 0U);',
)
HOST_HEADERS=['#include <furi.h>','#include <gui/gui.h>','#include <gui/view_holder.h>']
def add(family,scenario,prompt,rationale,body,extra_sources=(),extra_headers=()):
    counts[family]+=1; cid=f'b008_train_{SHORT[family]}_{counts[family]:02}'
    paths=sorted(set(FAMS[family]['sources'])|HOST|set(extra_sources)); metadata=[MAN[x] for x in paths]
    headers=HOST_HEADERS+['#include <'+p.replace('applications/services/gui/modules/','gui/modules/')+'>' for p in extra_headers]
    host_code=HOST_CODE_POPUP if family=='gui_popup_feedback_lifecycle' else HOST_CODE
    code='\n'.join(headers)+'\n\n'+host_code+'\n'+f'int32_t {cid}_app(void* context) {{\n    UNUSED(context);\n{body.strip()}\n    return 0;\n}}\n'
    famfile=f'''App(
    appid="{cid}",
    name="{cid} GUI Utility",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="{cid}_app",
    stack_size=4096,
    fap_category="Examples",
)
'''
    seed={'candidate_id':cid,'bucket':'B','task_category':'native_app_synthesis','task_family':family,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':metadata[0]['git_commit'],'git_blob_shas':{p:MAN[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:MAN[p]['sha256'] for p in paths},'license':'GPL-3.0','pin_version':metadata[0]['pin_version'],'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':famfile,cid+'.c':code},'initial_broken_files':{}}
    rows.append({'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'scenario':scenario})

# Submenu: IDs are unique and stable, label mutation/removal uses callback IDs.
add('gui_submenu_selection','unique submenu action IDs survive label update and removal','Create an app with three submenu actions using unique callback IDs; select one action, change its label, remove another by ID, then show the remaining submenu.','Submenu selection and mutation use the caller-assigned callback ID. Unique IDs avoid the API behavior where label changes/removal stop at the first matching duplicate. The callback context remains alive until the attached view is detached.','''    uint32_t selected_id = 20U;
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
    submenu_free(menu);''',extra_headers=['applications/services/gui/modules/submenu.h'],extra_sources=())
# callback helper inserted in code per candidate
# Rewrite candidate code post-generation below with safe per-family callback definitions.

add('gui_submenu_selection','locked submenu item presents a reason while an unlocked action remains selected','Build a submenu with an explanatory locked item and a separate unlocked action. Keep the callback wired only for selectable actions and leave the locked row’s disabled state to the module.','The API accepts lock state and a stored explanation at insertion time. The unlocked action has its own unique index and callback context; this task does not claim that a locked item dispatches a callback.','''    uint32_t action = 0U;
    Submenu* menu = submenu_alloc();
    submenu_add_lockable_item(menu, "Premium export", 71U, submenu_action, &action, true, "Choose a profile first");
    submenu_add_item(menu, "Choose profile", 72U, submenu_action, &action);
    submenu_set_selected_item(menu, 72U);
    furi_check(submenu_get_selected_item(menu) == 72U);
    display_until_back(submenu_get_view(menu));
    submenu_free(menu);''',extra_headers=['applications/services/gui/modules/submenu.h'])
add('gui_submenu_selection','extended submenu callback receives an input type through a stable context','Create a submenu item using the extended callback signature and a caller-owned event context. Present the view and retain that context until the host detaches the view.','The extended callback type carries both the callback index and `InputType`; this sample configures that source-defined wiring but makes no claim that a particular input event occurred.','''    SubmenuActionContext action = {0U, InputTypeMAX};
    Submenu* menu = submenu_alloc();
    submenu_add_item_ex(menu, "Open details", 83U, submenu_action_ex, &action);
    submenu_set_selected_item(menu, 83U);
    display_until_back(submenu_get_view(menu));
    submenu_free(menu);''',extra_headers=['applications/services/gui/modules/submenu.h'])

# VariableItemList: clamp a reduced range, keep contexts distinct, and preserve lock reason.
add('gui_variable_item_settings','reduced settings range clamps its current index explicitly','Create a settings list with three values, select the last value, reduce the range to two, and explicitly clamp the stored index before displaying it.','The module does not clamp `current_value_index` when `values_count` shrinks. The app performs the clamp itself and verifies the current index remains within the new range.','''    SettingContext rate_state = {0U};
    VariableItemList* list = variable_item_list_alloc();
    variable_item_list_set_header(list, "Radio");
    VariableItem* rate = variable_item_list_add(list, "Rate", 3U, setting_changed, &rate_state);
    variable_item_set_current_value_index(rate, 2U);
    variable_item_set_values_count(rate, 2U);
    if(variable_item_get_current_value_index(rate) >= 2U) variable_item_set_current_value_index(rate, 1U);
    furi_check(variable_item_get_current_value_index(rate) == 1U);
    variable_item_set_current_value_text(rate, "Fast");
    display_until_back(variable_item_list_get_view(list));
    variable_item_list_free(list);''',extra_headers=['applications/services/gui/modules/variable_item_list.h'])
add('gui_variable_item_settings','each settings row updates only its caller-owned context','Configure two rows with distinct setting contexts and the same change callback. Confirm the list retains each context and present the settings view.','The callback reads the context from the item it receives, so per-row state is not stored in a shared global. Both context objects live until the view is detached and list is freed.','''    SettingContext baud = {.value = 0U};
    SettingContext parity = {.value = 1U};
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* baud_item = variable_item_list_add(list, "Baud", 4U, setting_changed, &baud);
    VariableItem* parity_item = variable_item_list_add(list, "Parity", 2U, setting_changed, &parity);
    furi_check(variable_item_get_context(baud_item) == &baud);
    furi_check(variable_item_get_context(parity_item) == &parity);
    display_until_back(variable_item_list_get_view(list));
    variable_item_list_free(list);''',extra_headers=['applications/services/gui/modules/variable_item_list.h'])
add('gui_variable_item_settings','unavailable setting unlocks using its retained explanation','Create a setting with two choices, mark it locked with a reason, then unlock it while passing a null reason so the module retains its previous message for future relocking.','`variable_item_set_locked(item, false, NULL)` changes the lock flag but keeps the stored message; relocking with a null message can reuse that saved text. This is an API configuration scenario, not a claim about observed rendering.','''    VariableItemList* list = variable_item_list_alloc();
    VariableItem* item = variable_item_list_add(list, "Advanced", 2U, setting_changed, NULL);
    variable_item_set_locked(item, true, "Requires advanced mode");
    variable_item_set_locked(item, false, NULL);
    variable_item_set_current_value_index(item, 1U);
    variable_item_set_locked(item, true, NULL);
    furi_check(variable_item_get_current_value_index(item) == 1U);
    display_until_back(variable_item_list_get_view(list));
    variable_item_list_free(list);''',extra_headers=['applications/services/gui/modules/variable_item_list.h'])

# TextInput: result storage and validators remain caller-owned for the entire host lifetime.
add('gui_text_input_validation','bounded result buffer remains alive through the attached text-entry view','Configure a text input with a caller-owned 12-byte destination, minimum length, and result callback; keep the buffer and callback state alive until the view is detached.','The module receives a writable caller-owned buffer and byte capacity; its documented maximum text length is `size - 1`. Callback context and destination remain in scope throughout the attached view lifetime.','''    char result[12] = "";
    ResultContext state = {0U};
    TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Profile name");
    text_input_set_minimum_length(input, 3U);
    text_input_set_result_callback(input, text_result, &state, result, sizeof(result), true);
    furi_check(sizeof(result) - 1U == 11U);
    display_until_back(text_input_get_view(input));
    text_input_free(input);''',extra_headers=['applications/services/gui/modules/text_input.h','string.h'])
add('gui_text_input_validation','custom validator returns a field-specific error for malformed codes','Set a custom four-character uppercase-code validator on TextInput, confirm the configured validator/context pair, and keep the error string and validation context alive for the form.','The sample directly invokes its own validator with valid and invalid strings to verify that callback implementation. The getter checks only that TextInput stores the same callback/context; it does not claim a keyboard event invoked it.','''    ValidatorContext validator_context = {.prefix = 'A'};
    ResultContext result_state = {0U};
    char result[8] = "";
    TextInput* input = text_input_alloc();
    text_input_set_validator(input, validate_code, &validator_context);
    text_input_set_result_callback(input, text_result, &result_state, result, sizeof(result), false);
    furi_check(text_input_get_validator_callback(input) == validate_code);
    furi_check(text_input_get_validator_callback_context(input) == &validator_context);
    FuriString* error = furi_string_alloc();
    furi_check(validate_code("ABCD", error, &validator_context));
    furi_string_reset(error);
    furi_check(!validate_code("AB1", error, &validator_context));
    furi_check(furi_string_equal_str(error, "Use four uppercase letters"));
    furi_string_free(error);
    display_until_back(text_input_get_view(input));
    text_input_free(input);''',extra_headers=['applications/services/gui/modules/text_input.h','string.h'])
add('gui_text_input_validation','reset and rebind text input only after detaching the old view','Configure TextInput with one result buffer and context, display it, detach it, then reset and bind a second buffer/context before displaying again.','`text_input_reset` and buffer rebinding occur only after `display_until_back` has detached the old view. Both buffers and contexts remain alive until all input views using them are gone.','''    char first[8] = "first"; char second[10] = "second";
    ResultContext first_state = {0U}; ResultContext second_state = {0U};
    TextInput* input = text_input_alloc();
    text_input_set_result_callback(input, text_result, &first_state, first, sizeof(first), false);
    display_until_back(text_input_get_view(input));
    text_input_reset(input);
    text_input_set_header_text(input, "New label");
    text_input_set_result_callback(input, text_result, &second_state, second, sizeof(second), true);
    display_until_back(text_input_get_view(input));
    text_input_free(input);''',extra_headers=['applications/services/gui/modules/text_input.h','string.h'])

# ByteInput: buffers and callback state live outside the module and outlast the view.
add('gui_byte_input_buffer_editing','fixed byte editor binds a caller-owned packet buffer and separate save/change handlers','Configure ByteInput over a persistent four-byte settings packet with separate changed and save callbacks, then detach the view before the packet or context leaves scope.','The API stores the caller’s byte pointer/count and callback context. The sample sizes the buffer from its declared count and wires distinct callbacks without claiming their event order or that an edit occurred.','''    uint8_t packet[4] = {0x10U, 0x20U, 0x30U, 0x40U};
    ByteEditContext state = {0U, false};
    ByteInput* input = byte_input_alloc();
    byte_input_set_header_text(input, "Packet bytes");
    byte_input_set_result_callback(input, bytes_saved, bytes_changed, &state, packet, (uint8_t)sizeof(packet));
    display_until_back(byte_input_get_view(input));
    byte_input_free(input);''',extra_headers=['applications/services/gui/modules/byte_input.h'])
add('gui_byte_input_buffer_editing','byte field editor enforces buffer capacity before binding the view','Create a byte input with a caller-owned three-byte field array and a selected field count; check the count against array capacity before passing the buffer to the module.','`bytes_count` is the exact number of writable entries exposed by ByteInput. The precondition is checked before configuration, and storage remains in scope through view detachment.','''    uint8_t fields[3] = {1U, 0U, 5U};
    const uint8_t field_count = 3U;
    ByteEditContext state = {0U, false};
    furi_check(field_count <= sizeof(fields) / sizeof(fields[0]));
    ByteInput* input = byte_input_alloc();
    byte_input_set_result_callback(input, bytes_saved, bytes_changed, &state, fields, field_count);
    display_until_back(byte_input_get_view(input));
    byte_input_free(input);''',extra_headers=['applications/services/gui/modules/byte_input.h'])
add('gui_byte_input_buffer_editing','configuration save callback is wired separately from dirty-state callback','Use ByteInput callbacks to mark a local form dirty when bytes change and to mark it submitted on save. Keep the context and caller-owned byte array alive until after detaching the view.','Changed and save callbacks have separate typedefs and are registered independently. The callbacks update disjoint state fields; source review can verify the wiring, while no callback invocation is asserted.','''    uint8_t configuration[2] = {0xA5U, 0x5AU};
    ByteEditContext state = {0U, false};
    ByteInput* input = byte_input_alloc();
    byte_input_set_result_callback(input, bytes_saved, bytes_changed, &state, configuration, 2U);
    display_until_back(byte_input_get_view(input));
    byte_input_free(input);''',extra_headers=['applications/services/gui/modules/byte_input.h'])

# ButtonMenu: stable action IDs, borrowed labels with static storage, and reset before rebuild.
add('gui_button_menu_actions','button menu selection uses unique action IDs rather than item positions','Create a ButtonMenu with unique callback IDs, select one by ID, and configure common/control button drawing types with static labels.','The API’s `set_selected_item` argument is the callback identifier used to find the item, not its insertion position. Static labels/header outlive the view.','''    ButtonMenu* menu = button_menu_alloc();
    button_menu_set_header(menu, "Choose action");
    button_menu_add_item(menu, "Read", 101, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_add_item(menu, "Write", 202, button_action, ButtonMenuItemTypeControl, NULL);
    button_menu_add_item(menu, "Exit", 303, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_set_selected_item(menu, 202U);
    display_until_back(button_menu_get_view(menu));
    button_menu_free(menu);''',extra_headers=['applications/services/gui/modules/button_menu.h'])
add('gui_button_menu_actions','control and common buttons dispatch into distinct caller context','Build a button menu whose callback stores the selected ID and InputType in a caller-owned context; keep that context alive for the full displayed menu lifetime.','The callback signature distinguishes action ID and input class. This sample demonstrates correct binding and context lifetime only; it does not claim a user selected either action.','''    ButtonActionState state = {0, InputTypeMAX};
    ButtonMenu* menu = button_menu_alloc();
    button_menu_add_item(menu, "Apply", 41, button_action, ButtonMenuItemTypeControl, &state);
    button_menu_add_item(menu, "Details", 42, button_action, ButtonMenuItemTypeCommon, &state);
    display_until_back(button_menu_get_view(menu));
    button_menu_free(menu);''',extra_headers=['applications/services/gui/modules/button_menu.h'])
add('gui_button_menu_actions','reset menu before rebuilding a second workflow phase','Populate a menu for an import phase, reset its rows, then repopulate it with unique export IDs and a new static header before attaching the view.','Reset removes the old menu elements before the second phase adds new action rows, preventing stale entries from accumulating. Borrowed label/header strings are static literals.','''    ButtonMenu* menu = button_menu_alloc();
    button_menu_set_header(menu, "Import");
    button_menu_add_item(menu, "From file", 11, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_reset(menu);
    button_menu_set_header(menu, "Export");
    button_menu_add_item(menu, "To file", 21, button_action, ButtonMenuItemTypeCommon, NULL);
    button_menu_add_item(menu, "To clipboard", 22, button_action, ButtonMenuItemTypeControl, NULL);
    button_menu_set_selected_item(menu, 22U);
    display_until_back(button_menu_get_view(menu));
    button_menu_free(menu);''',extra_headers=['applications/services/gui/modules/button_menu.h'])

# Widget: source-owned elements, borrowed callback context, no claims about rendered geometry.
add('gui_widget_composition','status panel combines copied text and one contextual action button','Create a Widget status panel with a multiline message and an action button whose callback writes to caller-owned state. Detach the view before freeing the widget or callback context.','Widget owns and frees its elements, while the callback context belongs to the caller and remains alive until detachment. No visual correctness or button invocation is claimed.','''    bool acknowledged = false;
    Widget* widget = widget_alloc();
    widget_add_string_multiline_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Import ready\\n3 files queued");
    widget_add_button_element(widget, GuiButtonTypeRight, "Continue", widget_action, &acknowledged);
    display_until_back(widget_get_view(widget));
    widget_free(widget);''',extra_headers=['applications/services/gui/modules/widget.h'])
add('gui_widget_composition','dynamic widget reset frees old elements before a new state panel is built','Build a waiting panel, reset its elements, and replace it with a completion panel before attaching the view. Free the widget only after the host detaches it.','`widget_reset` releases each owned element and clears the array; rebuilding after reset avoids retaining stale UI content. The strings are passed to copy-owning widget text elements.','''    Widget* widget = widget_alloc();
    widget_add_string_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Waiting for peer");
    widget_add_text_scroll_element(widget, 4U, 25U, 120U, 20U, "retry in 5s\\ncheck connection");
    widget_reset(widget);
    widget_add_string_element(widget, 4U, 12U, AlignLeft, AlignTop, FontPrimary, "Peer connected");
    widget_add_string_multiline_element(widget, 4U, 27U, AlignLeft, AlignTop, FontSecondary, "Session is ready");
    display_until_back(widget_get_view(widget));
    widget_free(widget);''',extra_headers=['applications/services/gui/modules/widget.h'])
add('gui_widget_composition','bounded text box element explicitly enables ellipsis on a fixed panel','Create a Widget with fixed text-box geometry and explicit strip-to-dots policy, alongside a separate scrollable diagnostic region. Keep the widget-owned elements alive until the view is detached.','The API accepts independent width/height and truncation behavior for the text box; the scroll region is a separate element. This is source-level layout configuration, not a visual assertion.','''    Widget* widget = widget_alloc();
    widget_add_text_box_element(widget, 2U, 2U, 124U, 18U, AlignLeft, AlignTop, "Long device identifier is safely clipped", true);
    widget_add_text_scroll_element(widget, 2U, 23U, 124U, 38U, "line one\\nline two\\nline three");
    display_until_back(widget_get_view(widget));
    widget_free(widget);''',extra_headers=['applications/services/gui/modules/widget.h'])

# Popup: never claim the cause of PopupCallback; borrowed view text stays static.
add('gui_popup_feedback_lifecycle','transient popup configuration sets timeout without inferring callback cause','Configure a popup message, callback, stable context, and timeout for a transient notice. Keep all borrowed values alive through view detachment and free.','Popup callback is source-defined for both short key input and timer expiry and carries no cause parameter. The sample only configures the timeout; it does not infer why a callback would run.','''    PopupResult result = {.thread_id = furi_thread_get_current_id(), .callbacks = 0U};
    Popup* popup = popup_alloc();
    popup_set_header(popup, "Sync", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Complete", 64U, 28U, AlignCenter, AlignTop);
    popup_set_context(popup, &result);
    popup_set_callback(popup, popup_result);
    popup_set_timeout(popup, 1500U);
    popup_enable_timeout(popup);
    display_until_back(popup_get_view(popup));
    popup_free(popup);''',extra_headers=['applications/services/gui/modules/popup.h'])
add('gui_popup_feedback_lifecycle','popup can remain open with automatic timeout disabled','Create a decision popup with static header/body text and an explicit result callback, disable its automatic timeout, and keep callback context alive until its view is detached.','Timeout is explicitly disabled, so the app does not claim an automatic dismissal interval. PopupCallback is registered without claiming to distinguish a key from timeout if either event reaches it.','''    PopupResult result = {.thread_id = furi_thread_get_current_id(), .callbacks = 0U};
    Popup* popup = popup_alloc();
    popup_set_header(popup, "Overwrite?", 64U, 2U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Existing file found", 64U, 25U, AlignCenter, AlignTop);
    popup_set_context(popup, &result);
    popup_set_callback(popup, popup_result);
    popup_disable_timeout(popup);
    display_until_back(popup_get_view(popup));
    popup_free(popup);''',extra_headers=['applications/services/gui/modules/popup.h'])
add('gui_popup_feedback_lifecycle','reset popup before reusing its storage for a second message','Configure and display a popup, detach its view, reset the popup, then configure a second static message and callback context before presenting it again.','Source reset clears borrowed text/icon pointers, callback/context and timeout state. Detachment precedes reset, and each callback context stays in scope until its associated display ends.','''    PopupResult first = {.thread_id = furi_thread_get_current_id(), .callbacks = 0U}; PopupResult second = {.thread_id = furi_thread_get_current_id(), .callbacks = 0U};
    Popup* popup = popup_alloc();
    popup_set_text(popup, "First notice", 64U, 24U, AlignCenter, AlignCenter);
    popup_set_context(popup, &first); popup_set_callback(popup, popup_result);
    popup_disable_timeout(popup);
    display_until_back(popup_get_view(popup));
    popup_reset(popup);
    popup_set_header(popup, "Next", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Second notice", 64U, 27U, AlignCenter, AlignTop);
    popup_set_context(popup, &second); popup_set_callback(popup, popup_result);
    popup_disable_timeout(popup);
    display_until_back(popup_get_view(popup));
    popup_free(popup);''',extra_headers=['applications/services/gui/modules/popup.h'])

# Candidate-local callbacks: contexts are stack objects held for the entire view lifetime.
callbacks={
'gui_submenu_selection':'''typedef struct { uint32_t selected; InputType input; } SubmenuActionContext;
static void submenu_action(void* context, uint32_t index) { UNUSED(context); UNUSED(index); }
static void submenu_action_ex(void* context, InputType type, uint32_t index) { SubmenuActionContext* state = context; state->selected = index; state->input = type; }
''',
'gui_variable_item_settings':'''typedef struct { uint8_t value; } SettingContext;
static void setting_changed(VariableItem* item) { SettingContext* state = variable_item_get_context(item); state->value = variable_item_get_current_value_index(item); }
''',
'gui_text_input_validation':'''typedef struct { uint8_t calls; } ResultContext;
typedef struct { char prefix; } ValidatorContext;
static void text_result(void* context) { ResultContext* state = context; state->calls++; }
static bool validate_code(const char* text, FuriString* error, void* context) {
    ValidatorContext* state = context;
    bool valid = strlen(text) == 4U && text[0] == state->prefix && text[1] >= 'A' && text[1] <= 'Z' && text[2] >= 'A' && text[2] <= 'Z' && text[3] >= 'A' && text[3] <= 'Z';
    if(!valid) furi_string_set_str(error, "Use four uppercase letters");
    return valid;
}
''',
'gui_byte_input_buffer_editing':'''typedef struct { uint8_t change_count; bool saved; } ByteEditContext;
static void bytes_saved(void* context) { ByteEditContext* state = context; state->saved = true; }
static void bytes_changed(void* context) { ByteEditContext* state = context; state->change_count++; }
''',
'gui_button_menu_actions':'''typedef struct { int32_t index; InputType input; } ButtonActionState;
static void button_action(void* context, int32_t index, InputType input) { if(context) { ButtonActionState* state = context; state->index = index; state->input = input; } }
''',
'gui_widget_composition':'''static void widget_action(GuiButtonType result, InputType input, void* context) { bool* acknowledged = context; UNUSED(result); UNUSED(input); *acknowledged = true; }
''',
'gui_popup_feedback_lifecycle':'''typedef struct { FuriThreadId thread_id; uint8_t callbacks; } PopupResult;
static void popup_result(void* context) { PopupResult* state = context; state->callbacks++; uint32_t flags = furi_thread_flags_set(state->thread_id, 2U); furi_check((flags & FuriFlagError) == 0U); }
''',
}
# Add callback definitions before entry point in every candidate.
for row in rows:
    seed=row['seed']; family=seed['task_family']; cid=seed['candidate_id']; files=seed['exact_answer_files']
    ckey=cid+'.c'; code=files[ckey]
    marker=f'int32_t {cid}_app(void* context) {{'
    assert marker in code
    code=code.replace(marker,callbacks[family]+'\n'+marker,1)
    files[ckey]=code
def static_function_names(code):
    import re
    return re.findall(r'\bstatic\s+(?:[\w*]+\s+)+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{', code)

def strip_unused_static(code):
    import re
    # Drop static callback definitions accidentally supplied by a family-wide helper
    # when this specific scenario does not register them. Leave all used helpers intact.
    while True:
        unused = next((name for name in static_function_names(code)
                       if len(re.findall(r'\b'+re.escape(name)+r'\b', code)) == 1), None)
        if unused is None: return code
        match = re.search(r'\bstatic\s+[^;{}]+?\b'+re.escape(unused)+r'\s*\([^;{}]*\)\s*\{', code)
        start=match.start(); brace=code.index('{',match.start()); depth=0
        for pos in range(brace,len(code)):
            if code[pos]=='{': depth+=1
            elif code[pos]=='}':
                depth-=1
                if depth==0:
                    end=pos+1
                    while end<len(code) and code[end]=='\n': end+=1
                    code=code[:start]+code[end:]
                    break
        else: raise RuntimeError('unterminated static helper '+unused)

for row in rows:
    seed=row['seed']; cid=seed['candidate_id']; code=seed['exact_answer_files'][cid+'.c']
    code=strip_unused_static(code)
    seed['exact_answer_files'][cid+'.c']=code
    if 'view_holder_set_view(holder, NULL);' not in code:
        raise RuntimeError('view must be detached before cleanup in '+cid)
    free_fn={'gui_submenu_selection':'submenu_free(', 'gui_variable_item_settings':'variable_item_list_free(', 'gui_text_input_validation':'text_input_free(', 'gui_byte_input_buffer_editing':'byte_input_free(', 'gui_button_menu_actions':'button_menu_free(', 'gui_widget_composition':'widget_free(', 'gui_popup_feedback_lifecycle':'popup_free('}[seed['task_family']]
    if code.index('view_holder_set_view(holder, NULL);') > code.index(free_fn):
        raise RuntimeError('active view cleanup order in '+cid)
    if seed['task_family']=='gui_popup_feedback_lifecycle':
        joined=seed['developer_prompt']+' '+seed['architectural_explanation']+' '+row['scenario']
        if 'distinguish timeout' in joined.lower() or 'distinguish cause' in joined.lower():
            raise RuntimeError('PopupCallback cannot distinguish timeout from key input: '+cid)

if len(rows)!=21: raise RuntimeError(f'expected 21 GUI pilot rows, got {len(rows)}')
for row in rows:
    seed=row['seed']; cid=seed['candidate_id']; code=seed['exact_answer_files'][cid+'.c']
    if not {'application.fam',cid+'.c'}<=set(seed['exact_answer_files']): raise RuntimeError(cid+' incomplete app')
    for name in static_function_names(code):
        if len(__import__('re').findall(r'\b'+__import__('re').escape(name)+r'\b', code)) < 2: raise RuntimeError(cid+' unused static helper '+name)
    for line in code.splitlines():
        if line.startswith('#include') and not (line.startswith('#include <') or line.startswith('#include "')): raise RuntimeError(cid+' malformed include')
    if seed['license']!='GPL-3.0' or row['generator']['session_id']!=SESSION: raise RuntimeError(cid+' provenance')
OUT.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print('wrote',len(rows),counts)
