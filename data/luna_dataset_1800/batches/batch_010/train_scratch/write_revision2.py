import json
import re
from pathlib import Path

HERE = Path(__file__).parent
SOURCE = HERE.parent / 'train_candidates.jsonl'
DEST = HERE.parent / 'train_candidates_revision2.jsonl'

REPLACEMENTS = {
    'b010_train_varitem_02': r'''#include <furi.h>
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

typedef struct { AppSignal signal; uint8_t mode; } ModeState;
typedef struct { ModeState* state; bool mode_item; } ModeContext;
static void mode_changed(VariableItem* item) {
    ModeContext* context = variable_item_get_context(item);
    if(context->mode_item) {
        context->state->mode = variable_item_get_current_value_index(item);
        notify_app(context->state->signal.thread_id, APP_EVENT_CALLBACK);
    }
}
int32_t b010_train_varitem_02_app(void* context) {
    UNUSED(context);
    ModeState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    ModeContext mode_context = {&state, true};
    ModeContext channel_context = {&state, false};
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* mode = variable_item_list_add(list, "Mode", 2U, mode_changed, &mode_context);
    VariableItem* channel = variable_item_list_add(list, "Channel", 8U, mode_changed, &channel_context);
    variable_item_set_current_value_index(channel, 7U);
    variable_item_set_current_value_text(mode, "Wide");
    variable_item_set_current_value_text(channel, "7");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        uint8_t count = state.mode == 0U ? 8U : 3U;
        uint8_t index = variable_item_get_current_value_index(channel);
        if(index >= count) {
            index = count - 1U;
            variable_item_set_current_value_index(channel, index);
        }
        variable_item_set_values_count(channel, count);
        static const char* const wide[] = {"0", "1", "2", "3", "4", "5", "6", "7"};
        static const char* const narrow[] = {"1", "6", "11"};
        variable_item_set_current_value_text(mode, state.mode == 0U ? "Wide" : "Narrow");
        variable_item_set_current_value_text(channel, state.mode == 0U ? wide[index] : narrow[index]);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);
    return 0;
}
''',
    'b010_train_varitem_03': r'''#include <furi.h>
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

typedef struct { AppSignal signal; bool advanced; } AccessState;
static void access_changed(VariableItem* item) {
    AccessState* state = variable_item_get_context(item);
    state->advanced = variable_item_get_current_value_index(item) != 0U;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_varitem_03_app(void* context) {
    UNUSED(context);
    AccessState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    VariableItemList* list = variable_item_list_alloc();
    VariableItem* prerequisite = variable_item_list_add(list, "Advanced mode", 2U, access_changed, &state);
    VariableItem* detail = variable_item_list_add(list, "Detail level", 3U, NULL, NULL);
    variable_item_set_current_value_text(prerequisite, "Off");
    variable_item_set_locked(detail, true, "Enable advanced mode first");
    uint32_t flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) {
        variable_item_set_current_value_text(prerequisite, state.advanced ? "On" : "Off");
        if(state.advanced) variable_item_set_locked(detail, false, NULL);
        else variable_item_set_locked(detail, true, NULL);
        flags = display_until_event(variable_item_list_get_view(list), &state.signal.thread_id);
    }
    variable_item_list_free(list);
    return 0;
}
''',
    'b010_train_textinput_03': r'''#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/text_input.h>
#include <stdint.h>
#include <string.h>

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

typedef enum { EndpointEntry, EndpointConfirmation, EndpointConfirmed } EndpointPhase;
typedef struct {
    AppSignal signal;
    bool entry_complete;
    bool confirmation_complete;
    EndpointPhase phase;
    char parsed_host[32];
    uint16_t parsed_port;
} EndpointState;

static bool parse_endpoint(const char* text, char* host, size_t host_capacity, uint16_t* port_out) {
    const char* colon = strchr(text, ':');
    if(!colon || colon == text || strchr(colon + 1, ':')) return false;
    size_t host_length = (size_t)(colon - text);
    if(host_length >= host_capacity) return false;
    for(size_t i = 0U; i < host_length; i++) {
        char c = text[i];
        bool allowed = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                       (c >= '0' && c <= '9') || c == '.' || c == '-';
        if(!allowed) return false;
    }
    if(text[0] == '.' || text[0] == '-' || text[host_length - 1U] == '.' || text[host_length - 1U] == '-') return false;
    const char* digits = colon + 1;
    if(*digits == '\0') return false;
    uint32_t port = 0U;
    for(const char* p = digits; *p; p++) {
        if(*p < '0' || *p > '9') return false;
        uint32_t digit = (uint32_t)(*p - '0');
        if(port > (65535U - digit) / 10U) return false;
        port = port * 10U + digit;
    }
    if(port == 0U) return false;
    memcpy(host, text, host_length);
    host[host_length] = '\0';
    *port_out = (uint16_t)port;
    return true;
}
static bool endpoint_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    char host[32];
    uint16_t port = 0U;
    bool valid = parse_endpoint(text, host, sizeof(host), &port);
    if(!valid) furi_string_set_str(error, "Use host:port; port must be 1-65535");
    return valid;
}
static void endpoint_result(void* context) {
    EndpointState* state = context;
    state->entry_complete = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static bool confirmation_validator(const char* text, FuriString* error, void* context) {
    UNUSED(context);
    bool valid = strcmp(text, "YES") == 0;
    if(!valid) furi_string_set_str(error, "Type YES to confirm");
    return valid;
}
static void confirmation_result(void* context) {
    EndpointState* state = context;
    state->confirmation_complete = true;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}

int32_t b010_train_textinput_03_app(void* context) {
    UNUSED(context);
    EndpointState state = {0};
    state.signal.thread_id = furi_thread_get_current_id();
    state.phase = EndpointEntry;
    char endpoint[48] = "";
    TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Host and port");
    text_input_set_minimum_length(input, 3U);
    text_input_set_validator(input, endpoint_validator, &state);
    text_input_set_result_callback(input, endpoint_result, &state, endpoint, sizeof(endpoint), true);
    uint32_t flags = display_until_event(text_input_get_view(input), &state.signal.thread_id);
    text_input_free(input);
    if((flags & APP_EVENT_BACK) || !(flags & APP_EVENT_CALLBACK) || !state.entry_complete) return 0;

    furi_check(state.phase == EndpointEntry);
    furi_check(parse_endpoint(endpoint, state.parsed_host, sizeof(state.parsed_host), &state.parsed_port));
    state.phase = EndpointConfirmation;
    char confirmation[4] = "";
    TextInput* confirm = text_input_alloc();
    text_input_set_header_text(confirm, "Type YES to confirm");
    text_input_set_minimum_length(confirm, 3U);
    text_input_set_validator(confirm, confirmation_validator, &state);
    text_input_set_result_callback(confirm, confirmation_result, &state, confirmation, sizeof(confirmation), true);
    flags = display_until_event(text_input_get_view(confirm), &state.signal.thread_id);
    text_input_free(confirm);
    if((flags & APP_EVENT_CALLBACK) && state.confirmation_complete) {
        furi_check(state.phase == EndpointConfirmation);
        furi_check(strcmp(confirmation, "YES") == 0);
        state.phase = EndpointConfirmed;
        furi_check(state.parsed_host[0] != '\0' && state.parsed_port > 0U);
    }
    return 0;
}
''',
    'b010_train_widget_01': r'''#include <furi.h>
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
'''
}

original_rows = [json.loads(line) for line in SOURCE.read_text().splitlines() if line.strip()]
rows = json.loads(json.dumps(original_rows))
assert len(rows) == 20
ids = [row['seed']['candidate_id'] for row in rows]
assert len(ids) == len(set(ids))
assert set(REPLACEMENTS).issubset(ids)
for row in rows:
    cid = row['seed']['candidate_id']
    c_files = [name for name in row['seed']['exact_answer_files'] if name.endswith('.c')]
    assert len(c_files) == 1 and 'application.fam' in row['seed']['exact_answer_files']
    if cid in REPLACEMENTS:
        row['seed']['exact_answer_files'][c_files[0]] = REPLACEMENTS[cid]

with DEST.open('w') as out:
    for row in rows:
        out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')

# Ensure only requested rows changed, with complete source pairs and no malformed includes.
new_rows = [json.loads(line) for line in DEST.read_text().splitlines()]
assert [r['seed']['candidate_id'] for r in new_rows] == ids
changed = []
for old, new in zip(original_rows, new_rows):
    assert old['seed']['candidate_id'] == new['seed']['candidate_id']
    if old != new:
        changed.append(new['seed']['candidate_id'])
        old_answers = old['seed']['exact_answer_files']
        new_answers = new['seed']['exact_answer_files']
        assert old_answers.keys() == new_answers.keys()
        c_names = {name for name in old_answers if name.endswith('.c')}
        assert len(c_names) == 1
        assert {name for name in c_names if old_answers[name] != new_answers[name]} == c_names
assert changed == list(REPLACEMENTS)
for row in new_rows:
    c_name = next(k for k in row['seed']['exact_answer_files'] if k.endswith('.c'))
    text = row['seed']['exact_answer_files'][c_name]
    for line in text.splitlines():
        if line.startswith('#include'):
            assert line.startswith('#include <') or line.startswith('#include "')
    definitions = re.findall(r'^static\s+(?!const\b)[^;=]*?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{', text, re.M)
    for name in definitions:
        assert len(re.findall(r'\b' + re.escape(name) + r'\b', text)) >= 2, (row['seed']['candidate_id'], name)
    assert 'application.fam' in row['seed']['exact_answer_files']

by_id = {row['seed']['candidate_id']: row['seed']['exact_answer_files'] for row in new_rows}
checks = {
    'b010_train_varitem_02': ['variable_item_set_current_value_text(mode, state.mode == 0U ? "Wide" : "Narrow")'],
    'b010_train_varitem_03': ['variable_item_set_current_value_text(prerequisite, state.advanced ? "On" : "Off")'],
    'b010_train_textinput_03': ['state.parsed_host', 'state.parsed_port', 'EndpointConfirmation', 'confirmation_validator', 'state.phase = EndpointConfirmed'],
    'b010_train_widget_01': ['state.result == GuiButtonTypeLeft', 'state.retry_count++', 'state.phase = TransferRetryScheduled', 'state.result == GuiButtonTypeRight', 'state.phase = TransferContinued'],
}
for candidate_id, needles in checks.items():
    c_name = next(name for name in by_id[candidate_id] if name.endswith('.c'))
    for needle in needles:
        assert needle in by_id[candidate_id][c_name], (candidate_id, needle)
print(f'Wrote {DEST} with {len(rows)} rows; corrected {len(REPLACEMENTS)} C answers.')
print('Preflight passed: IDs/provenance/splits preserved; only four C answers changed; complete app files, include syntax, static references, and targeted semantic markers checked.')
