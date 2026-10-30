import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

root = Path.cwd()
data = root / 'data/luna_dataset_1800'
progress = json.load(open(data / 'progress.json'))
rows = [json.loads(line) for line in open(data / progress['export'] / 'train.jsonl')]
submenu_parent = next(row for row in rows if row['candidate_id'] == 'b010_train_submenu_03')
text_parent = next(row for row in rows if row['candidate_id'] == 'b010_train_textinput_01')
seed = {key: submenu_parent[key] for key in (
    'bucket', 'task_category', 'task_family', 'origin_type', 'source_repo', 'repo_key',
    'source_paths', 'git_commit', 'git_blob_shas', 'sha256_hashes', 'license', 'pin_version')}
for source in text_parent['source_paths']:
    if source not in seed['source_paths']:
        seed['source_paths'].append(source)
for key in ('git_blob_shas', 'sha256_hashes'):
    seed[key].update(text_parent[key])
seed['source_paths'] = sorted(seed['source_paths'])
seed.update({
    'candidate_id': 'b079_train_submenu_catalog_query_filter',
    'developer_prompt': (
        'Create a complete external app for searching a small built-in catalog. First collect a '
        '1–8 character query with TextInput, then rebuild a Submenu from catalog entries whose '
        'titles contain that query as a case-insensitive ASCII substring. Use stable catalog IDs '
        'as submenu callback values rather than filtered row positions. The catalog titles are '
        '"RFID inventory", "NFC tag reader", "Infrared remote", "Sub-GHz remote", '
        '"USB device logs", and "GPIO monitor". For query "rF", show only RFID inventory; '
        'for "rEmOtE", show the Infrared and Sub-GHz entries in their original order; for "zz", '
        'show a selectable "No matches - Search again" row that resets the text buffer and starts '
        'a fresh query. Selecting a real match must preserve its stable catalog ID. Back from '
        'either view exits cleanly. Keep the text buffer and callback context alive until each '
        'view is detached, rebuild the submenu only on the app thread after TextInput returns, and '
        'free each module after detachment.') ,
    'architectural_explanation': (
        'A bounded ASCII substring filter stages matching catalog indices before publishing them. '
        'Each Submenu item uses the catalog’s stable ID, so filtering and row compaction cannot '
        'change the selected record identity. TextInput and Submenu callbacks only store results '
        'and signal the app thread; view detachment and menu reconstruction happen after the '
        'wait returns, outside callbacks. The no-match sentinel resets and rebinds the same '
        'TextInput module. Callback state and borrowed buffers remain live through detachment. '
        'The example is grounded in the pinned TextInput and Submenu APIs; it makes no claim '
        'about executed GUI/device behavior.')
})
seed['exact_answer_files'] = {
    'application.fam': '''App(\n    appid="b079_catalog_search",\n    name="Catalog Search",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b079_catalog_search_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',
    'main.c': r'''#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/submenu.h>
#include <gui/modules/text_input.h>
#include <string.h>
#include <stdint.h>

enum {
    APP_EVENT_BACK = 1U,
    APP_EVENT_READY = 2U,
    QUERY_CAPACITY = 9U,
    MAX_MATCHES = 6U,
    NO_MATCH_ID = 0xFFFFFFFEU,
    NO_SELECTION = 0xFFFFFFFFU,
};

typedef struct {
    uint32_t id;
    const char* title;
} CatalogEntry;

static const CatalogEntry catalog[] = {
    {101U, "RFID inventory"},
    {102U, "NFC tag reader"},
    {103U, "Infrared remote"},
    {104U, "Sub-GHz remote"},
    {105U, "USB device logs"},
    {106U, "GPIO monitor"},
};

typedef struct {
    FuriThreadId thread_id;
    uint32_t selected_id;
    bool query_ready;
    bool search_again;
} SearchState;

static void notify_app(FuriThreadId thread_id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(thread_id, event);
    furi_check((result & FuriFlagError) == 0U);
}

static char ascii_lower(char value) {
    if(value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static bool contains_ascii_casefold(const char* title, const char* query) {
    if(title == NULL || query == NULL || query[0] == '\0') {
        return false;
    }
    size_t title_length = strlen(title);
    size_t query_length = strlen(query);
    if(query_length > title_length) {
        return false;
    }
    for(size_t start = 0U; start <= title_length - query_length; start++) {
        size_t offset = 0U;
        while(offset < query_length &&
              ascii_lower(title[start + offset]) == ascii_lower(query[offset])) {
            offset++;
        }
        if(offset == query_length) {
            return true;
        }
    }
    return false;
}

static bool filter_catalog(
    const char* query,
    uint32_t* match_ids,
    size_t match_capacity,
    size_t* match_count) {
    if(query == NULL || match_ids == NULL || match_count == NULL) {
        return false;
    }
    size_t query_length = strlen(query);
    if(query_length == 0U || query_length > QUERY_CAPACITY - 1U) {
        return false;
    }

    uint32_t staged[MAX_MATCHES] = {0U};
    size_t staged_count = 0U;
    for(size_t i = 0U; i < sizeof(catalog) / sizeof(catalog[0]); i++) {
        if(contains_ascii_casefold(catalog[i].title, query)) {
            if(staged_count >= MAX_MATCHES) {
                return false;
            }
            staged[staged_count++] = catalog[i].id;
        }
    }
    if(staged_count > match_capacity) {
        return false;
    }
    for(size_t i = 0U; i < staged_count; i++) {
        match_ids[i] = staged[i];
    }
    *match_count = staged_count;
    return true;
}

static bool id_is_match(const uint32_t* match_ids, size_t match_count, uint32_t id) {
    for(size_t i = 0U; i < match_count; i++) {
        if(match_ids[i] == id) {
            return true;
        }
    }
    return false;
}

static void back_callback(void* context) {
    FuriThreadId* thread_id = context;
    furi_check(thread_id != NULL);
    notify_app(*thread_id, APP_EVENT_BACK);
}

static uint32_t display_until_event(View* view, FuriThreadId* thread_id) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, back_callback, thread_id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);

    uint32_t flags = furi_thread_flags_wait(
        APP_EVENT_BACK | APP_EVENT_READY, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (APP_EVENT_BACK | APP_EVENT_READY)) != 0U);

    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}

static void query_ready_callback(void* context) {
    SearchState* state = context;
    furi_check(state != NULL);
    state->query_ready = true;
    notify_app(state->thread_id, APP_EVENT_READY);
}

static void catalog_selected_callback(void* context, uint32_t id) {
    SearchState* state = context;
    furi_check(state != NULL);
    state->selected_id = id;
    state->search_again = id == NO_MATCH_ID;
    notify_app(state->thread_id, APP_EVENT_READY);
}

static void run_filter_checks(void) {
    uint32_t ids[MAX_MATCHES] = {0U};
    size_t count = 0U;
    furi_check(filter_catalog("rF", ids, MAX_MATCHES, &count));
    furi_check(count == 1U && ids[0] == 101U);
    furi_check(filter_catalog("rEmOtE", ids, MAX_MATCHES, &count));
    furi_check(count == 2U && ids[0] == 103U && ids[1] == 104U);
    furi_check(filter_catalog("zz", ids, MAX_MATCHES, &count));
    furi_check(count == 0U);

    uint32_t preserved[1] = {77U};
    size_t previous_count = 42U;
    furi_check(!filter_catalog("remote", preserved, 1U, &previous_count));
    furi_check(preserved[0] == 77U && previous_count == 42U);
}

int32_t b079_catalog_search_app(void* context) {
    UNUSED(context);
    run_filter_checks();

    SearchState state = {
        .thread_id = furi_thread_get_current_id(),
        .selected_id = NO_SELECTION,
        .query_ready = false,
        .search_again = false,
    };
    char query[QUERY_CAPACITY] = {0};
    TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Search titles");
    text_input_set_minimum_length(input, 1U);

    bool finished = false;
    while(!finished) {
        state.query_ready = false;
        state.search_again = false;
        state.selected_id = NO_SELECTION;
        text_input_reset(input);
        text_input_set_header_text(input, "Search titles");
        query[0] = '\0';
        text_input_set_result_callback(input, query_ready_callback, &state, query, sizeof(query), true);
        uint32_t query_event = display_until_event(text_input_get_view(input), &state.thread_id);
        if((query_event & APP_EVENT_BACK) != 0U) {
            finished = true;
        } else {
            furi_check(state.query_ready);
            uint32_t match_ids[MAX_MATCHES] = {0U};
            size_t match_count = 0U;
            furi_check(filter_catalog(query, match_ids, MAX_MATCHES, &match_count));

            Submenu* results = submenu_alloc();
            submenu_set_header(results, "Catalog matches");
            if(match_count == 0U) {
                submenu_add_item(results, "No matches - Search again", NO_MATCH_ID, catalog_selected_callback, &state);
            } else {
                for(size_t i = 0U; i < match_count; i++) {
                    const CatalogEntry* entry = NULL;
                    for(size_t j = 0U; j < sizeof(catalog) / sizeof(catalog[0]); j++) {
                        if(catalog[j].id == match_ids[i]) {
                            entry = &catalog[j];
                            break;
                        }
                    }
                    furi_check(entry != NULL);
                    submenu_add_item(results, entry->title, entry->id, catalog_selected_callback, &state);
                }
            }

            uint32_t result_event = display_until_event(submenu_get_view(results), &state.thread_id);
            submenu_free(results);
            if((result_event & APP_EVENT_BACK) != 0U) {
                finished = true;
            } else {
                furi_check(state.selected_id != NO_SELECTION);
                if(state.search_again) {
                    furi_check(match_count == 0U && state.selected_id == NO_MATCH_ID);
                } else {
                    furi_check(match_count > 0U);
                    furi_check(id_is_match(match_ids, match_count, state.selected_id));
                    finished = true;
                }
            }
        }
    }

    text_input_free(input);
    return 0;
}
'''
}
seed['initial_broken_files'] = {}
RawCandidateSeed.model_validate(seed)
row = {
    'seed': seed,
    'split': 'train',
    'generator': {
        'model': 'gpt-6-luna',
        'effort': 'medium',
        'method': 'native_agent_authored',
        'session_id': '01a1894c-a0f5-72f0-a65a-ce26afdba55a',
    },
    'scenario': 'case-insensitive bounded query, stable-ID submenu rebuild, no-match retry, and back cleanup',
}
out = data / 'batches/batch_079/train_candidates.jsonl'
out.write_text(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
