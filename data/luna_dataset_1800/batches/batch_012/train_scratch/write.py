import json
from pathlib import Path

ROOT = Path('data/luna_dataset_1800')
PARENT_RELEASE = ROOT / 'batches/batch_008/revision2/run/release/train.jsonl'
OUT = ROOT / 'batches/batch_012/train_candidates.jsonl'
SESSION = '01a1894c-a0f5-72f0-a65a-ce26afdba55a'
parents = {r['candidate_id']: r for r in map(json.loads, PARENT_RELEASE.read_text().splitlines())}

# Each transformation introduces one API contract mismatch in one complete accepted app.
# The corrected answer is copied verbatim from the accepted parent release.
SPECS = [
    {
        'parent': 'b008_train_submenu_01',
        'needle': 'static void submenu_action(void* context, uint32_t index) { UNUSED(context); UNUSED(index); }',
        'replacement': 'static void submenu_action(void* context, uint32_t index, InputType type) { UNUSED(context); UNUSED(index); UNUSED(type); }',
        'behavior': 'submenu item callback signature',
        'prompt': 'The pinned SDK build reports an incompatible callback type at the submenu item registration in `b008_train_submenu_01.c`. Repair the complete app files using the exported callback contract, preserving the ID-based menu behavior and cleanup.',
        'rationale': 'The standard SubmenuItemCallback takes context and a uint32_t item ID. The broken function adds a third InputType parameter, so it cannot be registered as that callback. Restore the exact exported callback shape while retaining the selected ID behavior.',
        'scenario': 'repair submenu item callback parameter count against SubmenuItemCallback',
        'change': 'Added an unsupported third InputType parameter to the standard submenu callback; restore the exported two-parameter callback type.',
    },
    {
        'parent': 'b008_train_submenu_02',
        'needle': 'submenu_add_lockable_item(menu, "Premium export", 71U, submenu_action, &action, true, "Choose a profile first");',
        'replacement': 'submenu_add_lockable_item(menu, "Premium export", 71U, submenu_action, true, &action, "Choose a profile first");',
        'behavior': 'lockable submenu item construction',
        'prompt': 'The pinned SDK build reports argument type mismatches at `submenu_add_lockable_item` in `b008_train_submenu_02.c`. Repair the complete app files using the exported parameter order while preserving the lock explanation, enabled row, and cleanup.',
        'rationale': 'The pinned API orders the lockable-item arguments as callback, callback context, locked boolean, and locked message. The broken call swaps context and the boolean, producing pointer/bool type mismatches. Restore the declared order without changing the lock state or message.',
        'scenario': 'repair lockable submenu context and boolean argument order',
        'change': 'Swapped the callback context pointer and locked boolean at the lockable-item call, violating the pinned parameter types/order.',
    },
    {
        'parent': 'b008_train_varitem_01',
        'needle': 'static void setting_changed(VariableItem* item) { SettingContext* state = variable_item_get_context(item); state->value = variable_item_get_current_value_index(item); }',
        'replacement': 'static void setting_changed(VariableItem* item, uint8_t row_index) { UNUSED(row_index); SettingContext* state = variable_item_get_context(item); state->value = variable_item_get_current_value_index(item); }',
        'behavior': 'variable-item value-change callback',
        'prompt': 'The pinned SDK build reports that the value-change callback registered for the Rate item has an incompatible type. Repair the complete app files with the exported VariableItemChangeCallback signature; preserve the index-clamp behavior and teardown.',
        'rationale': 'VariableItemChangeCallback receives one VariableItem pointer. The broken function adds an extra row-index argument, so its function-pointer type does not match `variable_item_list_add`. Restore the one-argument callback and continue obtaining the value index from the item API.',
        'scenario': 'repair VariableItemChangeCallback extra parameter mismatch',
        'change': 'Added an extra callback parameter even though VariableItemChangeCallback accepts only the changed VariableItem pointer.',
    },
    {
        'parent': 'b008_train_varitem_02',
        'needle': 'variable_item_get_context(baud_item) == &baud',
        'replacement': 'variable_item_get_context(list) == &baud',
        'behavior': 'per-item context lookup',
        'prompt': 'The pinned SDK build reports an incompatible pointer argument at the Baud context getter in `b008_train_varitem_02.c`. Repair the complete app files so the context lookup is made on the correct exported item type, preserving the two distinct row contexts.',
        'rationale': '`variable_item_get_context` takes a `VariableItem*`, while `list` is a `VariableItemList*`. The broken call passes the list container where the API requires the Baud item. Use the existing item handle so the context pointer check continues to verify the per-row binding.',
        'scenario': 'repair per-item context getter receiving list container instead of item',
        'change': 'Passed the VariableItemList container to an API that accepts a VariableItem pointer.',
    },
    {
        'parent': 'b008_train_varitem_03',
        'needle': 'variable_item_set_locked(item, true, "Requires advanced mode");',
        'replacement': 'variable_item_set_locked(item, "Requires advanced mode", true);',
        'behavior': 'variable-item lock configuration',
        'prompt': 'The pinned SDK build reports argument type mismatches in the lock-state call in `b008_train_varitem_03.c`. Repair the complete app files using the exported `variable_item_set_locked` parameter types, retaining the lock-message lifecycle and cleanup.',
        'rationale': 'The API parameters are item, boolean locked state, then a `const char*` message. The broken call reverses the latter two arguments, passing a string pointer as a boolean and a boolean as a string pointer. Restore the declared order so the explanatory message remains retained through the unlock/relock sequence.',
        'scenario': 'repair variable-item locked-state and message argument order',
        'change': 'Swapped the lock boolean and retained-message arguments at variable_item_set_locked.',
    },
    {
        'parent': 'b008_train_textinput_01',
        'needle': 'static void text_result(void* context) { ResultContext* state = context; state->calls++; }',
        'replacement': 'static void text_result(void* context, size_t result_length) { UNUSED(result_length); ResultContext* state = context; state->calls++; }',
        'behavior': 'TextInput result callback registration',
        'prompt': 'The pinned SDK build reports an incompatible result-callback type at `text_input_set_result_callback` in `b008_train_textinput_01.c`. Repair the complete app files with the exported callback signature, preserving the caller-owned buffer and its lifetime.',
        'rationale': 'TextInputCallback takes only a context pointer. The broken result function adds a length parameter not supplied by the module. Restore the exported one-argument callback contract; the buffer length remains configured separately by the setter.',
        'scenario': 'repair TextInputCallback result signature with unsupported length parameter',
        'change': 'Added a result-length callback parameter that the pinned TextInputCallback does not provide.',
    },
    {
        'parent': 'b008_train_textinput_02',
        'needle': 'static bool validate_code(const char* text, FuriString* error, void* context) {',
        'replacement': 'static void validate_code(const char* text, FuriString* error, void* context) {',
        'behavior': 'TextInput validator result contract',
        'prompt': 'The pinned SDK build reports a return-type error for the configured validator in `b008_train_textinput_02.c`. Repair the complete app files using the exported validator contract while preserving its accepted/rejected code checks and error text.',
        'rationale': 'TextInputValidatorCallback returns `bool` to indicate whether the text is accepted. The broken function is declared `void`, making it incompatible with the registered callback and unusable in its direct validity checks. Restore the boolean result while retaining the validator behavior.',
        'scenario': 'repair TextInputValidatorCallback void versus bool return type',
        'change': 'Changed the validator return type from the exported bool result to void.',
    },
    {
        'parent': 'b008_train_textinput_03',
        'needle': 'text_input_set_result_callback(input, text_result, &first_state, first, sizeof(first), false);',
        'replacement': 'text_input_set_result_callback(input, text_result, &first_state, sizeof(first), first, false);',
        'behavior': 'TextInput result buffer capacity binding',
        'prompt': 'The pinned SDK build reports incompatible argument types at the first TextInput result binding in `b008_train_textinput_03.c`. Repair the complete app files using the exported setter parameter order; preserve the detach/reset/rebind lifecycle and both caller-owned buffers.',
        'rationale': 'The setter expects the writable `char*` buffer followed by its `size_t` capacity. The broken call reverses those arguments, sending a size value where a pointer is required and a pointer where a size is required. Restore the buffer/capacity order; leave the second binding and lifecycle unchanged.',
        'scenario': 'repair TextInput buffer pointer and byte-capacity argument ordering',
        'change': 'Reversed the destination buffer and buffer-size arguments on the first TextInput binding.',
    },
    {
        'parent': 'b008_train_byteinput_01',
        'needle': 'static void bytes_changed(void* context) { ByteEditContext* state = context; state->change_count++; }',
        'replacement': 'static void bytes_changed(ByteEditContext* context) { ByteEditContext* state = context; state->change_count++; }',
        'behavior': 'ByteInput changed callback registration',
        'prompt': 'The pinned SDK build reports an incompatible type for the changed callback passed to ByteInput in `b008_train_byteinput_01.c`. Repair the complete app files with the exported callback typedef, keeping save/change handlers distinct and retaining buffer/context lifetime.',
        'rationale': 'ByteChangedCallback is declared as `void (*)(void*)`. The broken function instead declares a `ByteEditContext*` parameter, so its function-pointer type is incompatible despite using the same context layout. Restore the `void*` callback signature and cast/access context inside the function.',
        'scenario': 'repair ByteChangedCallback context parameter type',
        'change': 'Changed the changed-handler parameter from the API’s void pointer to the concrete context pointer type.',
    },
    {
        'parent': 'b008_train_byteinput_02',
        'needle': 'uint8_t fields[3] = {1U, 0U, 5U};',
        'replacement': 'char fields[3] = {1, 0, 5};',
        'behavior': 'ByteInput writable byte buffer binding',
        'prompt': 'The pinned SDK build reports an incompatible buffer pointer at `byte_input_set_result_callback` in `b008_train_byteinput_02.c`. Repair the complete app files so the caller-owned field array has the type required by ByteInput, preserving the capacity check and cleanup.',
        'rationale': 'The exported setter requires a writable `uint8_t*` buffer. The broken source declares the editor storage as `char[3]`, which is a distinct pointer type and cannot be passed as the byte array without a diagnostic. Restore byte-typed storage so capacity and element interpretation match the API.',
        'scenario': 'repair ByteInput buffer element type mismatch',
        'change': 'Declared the editor array as char elements although ByteInput requires uint8_t storage.',
    },
    {
        'parent': 'b008_train_buttonmenu_01',
        'needle': 'button_menu_set_selected_item(menu, 202U);',
        'replacement': 'button_menu_set_selected_item(menu, &menu);',
        'behavior': 'ButtonMenu selected callback ID argument',
        'prompt': 'The pinned SDK build reports a pointer-versus-integer mismatch at `button_menu_set_selected_item` in `b008_train_buttonmenu_01.c`. Repair the complete app files so the setter receives the exported selection value while preserving unique callback IDs and cleanup.',
        'rationale': 'The API takes the selected callback ID as a `uint32_t`, not a pointer to a menu object or handle. The broken call passes the address of the local menu pointer. Use the existing item ID 202 to select the intended row.',
        'scenario': 'repair ButtonMenu selected item passing a pointer instead of callback ID',
        'change': 'Passed the address of the ButtonMenu handle to a setter whose parameter is the selected uint32 callback ID.',
    },
    {
        'parent': 'b008_train_buttonmenu_02',
        'needle': 'button_menu_add_item(menu, "Apply", 41, button_action, ButtonMenuItemTypeControl, &state);',
        'replacement': 'button_menu_add_item(menu, "Apply", button_action, 41, ButtonMenuItemTypeControl, &state);',
        'behavior': 'ButtonMenu item callback and ID parameter ordering',
        'prompt': 'The pinned SDK build reports incompatible argument types in the Apply item registration in `b008_train_buttonmenu_02.c`. Repair the complete app files using the exported `button_menu_add_item` parameter order, preserving the action ID, callback context, and cleanup.',
        'rationale': 'The exported API takes the integer action ID before the callback function pointer. The broken call swaps these arguments, passing a function pointer as the ID and an integer as the callback. Restore the ID/callback ordering without changing either value.',
        'scenario': 'repair ButtonMenu item ID and callback argument order',
        'change': 'Swapped the action ID and callback function arguments in button_menu_add_item.',
    },
    {
        'parent': 'b008_train_widget_01',
        'needle': 'static void widget_action(GuiButtonType result, InputType input, void* context) { bool* acknowledged = context; UNUSED(result); UNUSED(input); *acknowledged = true; }',
        'replacement': 'static void widget_action(void* context, GuiButtonType result, InputType input) { bool* acknowledged = context; UNUSED(result); UNUSED(input); *acknowledged = true; }',
        'behavior': 'Widget button callback parameter order',
        'prompt': 'The pinned SDK build reports that the callback registered by `widget_add_button_element` has an incompatible type in `b008_train_widget_01.c`. Repair the complete app files using the exported ButtonCallback order, preserving the acknowledgment state and cleanup.',
        'rationale': 'The ButtonCallback contract is `(GuiButtonType result, InputType type, void* context)`. The broken definition puts the context pointer first, so it is incompatible with the Widget API. Restore the exact exported order while keeping the app-owned acknowledgment context.',
        'scenario': 'repair Widget ButtonCallback argument order',
        'change': 'Reordered Widget button callback parameters so context is incorrectly first instead of last.',
    },
    {
        'parent': 'b008_train_widget_03',
        'needle': '    widget_add_text_box_element(widget, 2U, 2U, 124U, 18U, AlignLeft, AlignTop, "Long device identifier is safely clipped", true);',
        'replacement': '    Widget* text_box = widget_add_text_box_element(widget, 2U, 2U, 124U, 18U, AlignLeft, AlignTop, "Long device identifier is safely clipped", true);\n    UNUSED(text_box);',
        'behavior': 'Widget text-box element return type',
        'prompt': 'The pinned SDK build reports an incompatible pointer assignment at the text-box element creation in `b008_train_widget_03.c`. Repair the complete app files using the exported return type while preserving the configured clipping/scroll elements and cleanup.',
        'rationale': '`widget_add_text_box_element` returns a `WidgetElement*`, not the owning `Widget*`. The broken source assigns the returned element to a Widget pointer. Use the correct element type if the handle is retained, or avoid retaining it; preserve the original text-box geometry and widget lifecycle.',
        'scenario': 'repair WidgetElement return value assigned to Widget pointer',
        'change': 'Captured a WidgetElement pointer result in a Widget pointer variable, confusing element ownership with the containing widget.',
    },
]

if len(SPECS) != 14: raise RuntimeError(f'expected 14 repairs, got {len(SPECS)}')
rows = []
seen_parent = set()
for i, spec in enumerate(SPECS, 1):
    parent_id = spec['parent']
    if parent_id in seen_parent: raise RuntimeError('duplicate parent ' + parent_id)
    seen_parent.add(parent_id)
    parent = parents.get(parent_id)
    if not parent or not parent.get('accepted') or parent.get('split') != 'train':
        raise RuntimeError('parent is not an accepted train release row: ' + parent_id)
    answer = parent['exact_answer_files']
    if set(answer) != {'application.fam', parent_id + '.c'}:
        raise RuntimeError('parent answer incomplete: ' + parent_id)
    broken = answer[parent_id + '.c']
    if broken.count(spec['needle']) != 1: raise RuntimeError('mutation anchor mismatch: ' + parent_id)
    broken = broken.replace(spec['needle'], spec['replacement'], 1)
    if broken == answer[parent_id + '.c']: raise RuntimeError('mutation made no change: ' + parent_id)
    cid = f"b012_train_repair_{parent_id}"
    seed = {
        'candidate_id': cid,
        'bucket': 'A',
        'task_category': 'compiler_error_repair',
        'task_family': parent['task_family'],
        'origin_type': parent['origin_type'],
        'source_repo': parent['source_repo'],
        'repo_key': parent['repo_key'],
        'source_paths': parent['source_paths'],
        'git_commit': parent['git_commit'],
        'git_blob_shas': parent['git_blob_shas'],
        'sha256_hashes': parent['sha256_hashes'],
        'license': parent['license'],
        'pin_version': parent['pin_version'],
        'developer_prompt': spec['prompt'],
        'architectural_explanation': spec['rationale'],
        'exact_answer_files': answer,
        'initial_broken_files': {'application.fam': answer['application.fam'], parent_id + '.c': broken},
    }
    rows.append({
        'seed': seed,
        'split': 'train',
        'generator': {'model': 'gpt-6-luna', 'effort': 'medium', 'method': 'native_agent_authored', 'session_id': SESSION},
        'scenario': spec['scenario'],
        'parent_candidate_id': parent_id,
        'transformation_description': spec['change'],
    })

# Final authoring preflight: answer must be byte-identical to accepted parent; broken input
# has both build files and exactly one anchored transformation.
for row, spec in zip(rows, SPECS):
    seed = row['seed']; pid = row['parent_candidate_id']; parent = parents[pid]
    assert seed['exact_answer_files'] == parent['exact_answer_files']
    assert set(seed['initial_broken_files']) == {'application.fam', pid + '.c'}
    assert seed['initial_broken_files']['application.fam'] == parent['exact_answer_files']['application.fam']
    assert seed['initial_broken_files'][pid + '.c'].count(spec['replacement']) >= 1
    assert row['split'] == 'train' and seed['task_category'] == 'compiler_error_repair' and seed['bucket'] == 'A'
    assert row['generator']['session_id'] == SESSION
OUT.write_text(''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows))
print('wrote', len(rows), 'repair candidates from', len(seen_parent), 'distinct accepted parents')
