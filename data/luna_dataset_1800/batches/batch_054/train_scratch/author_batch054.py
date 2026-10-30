import json
import pathlib
import sys
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

ROOT = pathlib.Path('data/luna_dataset_1800')
progress = json.loads((ROOT / 'progress.json').read_text())
export = ROOT / progress['export']
parent_id = 'b024_train_array_02'
parent = next(
    json.loads(line)
    for line in (export / 'train.jsonl').read_text().splitlines()
    if json.loads(line).get('candidate_id') == parent_id
)
assert parent['accepted'] and parent['split'] == 'train'
assert parent['answer_sha256'] == '3f6d6f2b60814cd3af4f0a7e4bf4dd126b93682fd2400dc499de1da2c97ec701'
base_files = parent['exact_answer_files']

MAIN_C = r'''#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    FuriString* label;
    int32_t value;
    bool active;
} TelemetryRecord;

typedef struct {
    char label[16];
    int32_t value;
    bool active;
} StagedRecord;

typedef enum {
    OperationInsert,
    OperationDelete,
} OperationKind;

typedef struct {
    OperationKind kind;
    const char* label;
    int32_t value;
} RecordOperation;

static void record_init(SimpleArrayElement* element) {
    TelemetryRecord* record = (TelemetryRecord*)element;
    record->label = furi_string_alloc();
    record->value = 0;
    record->active = false;
}

static void record_reset(SimpleArrayElement* element) {
    TelemetryRecord* record = (TelemetryRecord*)element;
    furi_string_free(record->label);
    record->label = NULL;
    record->value = 0;
    record->active = false;
}

static void record_copy(SimpleArrayElement* element, const SimpleArrayElement* other) {
    TelemetryRecord* destination = (TelemetryRecord*)element;
    const TelemetryRecord* source = (const TelemetryRecord*)other;
    furi_string_set(destination->label, source->label);
    destination->value = source->value;
    destination->active = source->active;
}

static const SimpleArrayConfig record_config = {
    .init = record_init,
    .reset = record_reset,
    .copy = record_copy,
    .type_size = sizeof(TelemetryRecord),
};

static int32_t find_record(const StagedRecord* records, uint32_t count, const char* label) {
    for(uint32_t i = 0U; i < count; i++) {
        if(strcmp(records[i].label, label) == 0) {
            return (int32_t)i;
        }
    }
    return -1;
}

static bool copy_label(char destination[16], const char* source) {
    if(source == NULL) {
        return false;
    }
    size_t length = strlen(source);
    if(length == 0U || length >= 16U) {
        return false;
    }
    memcpy(destination, source, length + 1U);
    return true;
}

static bool apply_membership_batch(
    SimpleArray* live,
    const RecordOperation* operations,
    size_t operation_count) {
    if(live == NULL || (operations == NULL && operation_count != 0U)) {
        return false;
    }
    uint32_t capacity = simple_array_get_count(live);
    if(capacity > 3U) {
        return false;
    }
    StagedRecord staged[3] = {0};
    uint32_t count = 0U;
    for(uint32_t i = 0U; i < capacity; i++) {
        const TelemetryRecord* record = (const TelemetryRecord*)simple_array_cget(live, i);
        if(record->active) {
            if(!copy_label(staged[count].label, furi_string_get_cstr(record->label))) {
                return false;
            }
            staged[count].value = record->value;
            staged[count].active = true;
            count++;
        }
    }

    for(size_t i = 0U; i < operation_count; i++) {
        const RecordOperation* operation = &operations[i];
        if(operation->label == NULL || operation->kind > OperationDelete) {
            return false;
        }
        int32_t found = find_record(staged, count, operation->label);
        if(operation->kind == OperationInsert) {
            if(found >= 0 || count == capacity || count >= 3U) {
                return false;
            }
            if(!copy_label(staged[count].label, operation->label)) {
                return false;
            }
            staged[count].value = operation->value;
            staged[count].active = true;
            count++;
        } else {
            if(found < 0) {
                return false;
            }
            for(uint32_t j = (uint32_t)found; j + 1U < count; j++) {
                staged[j] = staged[j + 1U];
            }
            count--;
            memset(&staged[count], 0, sizeof(staged[count]));
        }
    }

    for(uint32_t i = 0U; i < capacity; i++) {
        TelemetryRecord* destination = (TelemetryRecord*)simple_array_get(live, i);
        if(i < count) {
            furi_string_set_str(destination->label, staged[i].label);
            destination->value = staged[i].value;
            destination->active = true;
        } else {
            furi_string_reset(destination->label);
            destination->value = 0;
            destination->active = false;
        }
    }
    return true;
}

static const TelemetryRecord* find_live(const SimpleArray* records, const char* label) {
    uint32_t count = simple_array_get_count(records);
    for(uint32_t i = 0U; i < count; i++) {
        const TelemetryRecord* record = (const TelemetryRecord*)simple_array_cget(records, i);
        if(record->active && furi_string_equal_str(record->label, label)) {
            return record;
        }
    }
    return NULL;
}

int32_t b024_train_array_02_app(void* p) {
    UNUSED(p);
    SimpleArray* live = simple_array_alloc(&record_config);
    SimpleArray* snapshot = simple_array_alloc(&record_config);
    simple_array_init(live, 3U);
    simple_array_init(snapshot, 1U);
    TelemetryRecord* first = (TelemetryRecord*)simple_array_get(live, 0U);
    TelemetryRecord* second = (TelemetryRecord*)simple_array_get(live, 1U);
    furi_string_set_str(first->label, "battery_mv");
    first->value = 4020;
    first->active = true;
    furi_string_set_str(second->label, "board_c");
    second->value = 31;
    second->active = true;
    simple_array_copy(snapshot, live);

    const RecordOperation valid_batch[] = {
        {OperationInsert, "radio_rssi", -54},
        {OperationDelete, "battery_mv", 0},
        {OperationInsert, "usb_mv", 5000},
    };
    furi_check(apply_membership_batch(live, valid_batch, 3U));
    const TelemetryRecord* board = find_live(live, "board_c");
    const TelemetryRecord* radio = find_live(live, "radio_rssi");
    const TelemetryRecord* usb = find_live(live, "usb_mv");
    furi_check(simple_array_get_count(live) == 3U);
    furi_check(board != NULL && board->value == 31);
    furi_check(radio != NULL && radio->value == -54);
    furi_check(usb != NULL && usb->value == 5000);
    const TelemetryRecord* ordered0 = (const TelemetryRecord*)simple_array_cget(live, 0U);
    const TelemetryRecord* ordered1 = (const TelemetryRecord*)simple_array_cget(live, 1U);
    const TelemetryRecord* ordered2 = (const TelemetryRecord*)simple_array_cget(live, 2U);
    furi_check(furi_string_equal_str(ordered0->label, "board_c"));
    furi_check(furi_string_equal_str(ordered1->label, "radio_rssi"));
    furi_check(furi_string_equal_str(ordered2->label, "usb_mv"));

    const RecordOperation duplicate_batch[] = {{OperationInsert, "usb_mv", 1}};
    furi_check(!apply_membership_batch(live, duplicate_batch, 1U));
    const RecordOperation unknown_delete[] = {{OperationDelete, "missing", 0}};
    furi_check(!apply_membership_batch(live, unknown_delete, 1U));
    const RecordOperation late_failure[] = {
        {OperationDelete, "board_c", 0},
        {OperationInsert, "fan_rpm", 1200},
        {OperationDelete, "missing", 0},
    };
    furi_check(!apply_membership_batch(live, late_failure, 3U));
    furi_check(simple_array_get_count(live) == 3U);
    furi_check(find_live(live, "board_c") != NULL);
    furi_check(find_live(live, "radio_rssi") != NULL);
    furi_check(find_live(live, "usb_mv") != NULL);
    const RecordOperation capacity_failure[] = {{OperationInsert, "fan_rpm", 1200}};
    furi_check(!apply_membership_batch(live, capacity_failure, 1U));

    TelemetryRecord* changed = (TelemetryRecord*)simple_array_get(live, 0U);
    furi_string_set_str(changed->label, "board_temperature");
    changed->value = 33;
    const TelemetryRecord* saved0 = (const TelemetryRecord*)simple_array_cget(snapshot, 0U);
    const TelemetryRecord* saved1 = (const TelemetryRecord*)simple_array_cget(snapshot, 1U);
    furi_check(furi_string_equal_str(saved0->label, "battery_mv") && saved0->value == 4020);
    furi_check(furi_string_equal_str(saved1->label, "board_c") && saved1->value == 31);
    simple_array_free(snapshot);
    simple_array_free(live);
    return 0;
}
'''

candidate_id = 'b054_train_extend_array_membership_transaction'
seed = {
    key: parent[key]
    for key in (
        'bucket', 'task_category', 'task_family', 'origin_type', 'source_repo', 'repo_key',
        'source_paths', 'git_commit', 'git_blob_shas', 'sha256_hashes', 'license', 'pin_version',
    )
}
seed.update({
    'candidate_id': candidate_id,
    'developer_prompt': (
        'Extend the accepted owned telemetry-record snapshot app with a fixed-capacity, ordered membership transaction. '
        'Preserve the parent’s copied battery_mv=4020 and board_c=31 snapshot. Add operations that insert a unique key, '
        'delete an existing key with stable compaction, and let a later insert reuse the freed capacity. Validate the full '
        'ordered batch against staged plain values before changing any live FuriString or record. Reject duplicate insertion, '
        'unknown deletion, invalid labels, and capacity overflow without changing live membership, order, values, or owned labels. '
        'Demonstrate a successful batch that inserts radio_rssi=-54, deletes battery_mv, and inserts usb_mv=5000; verify final '
        'order board_c, radio_rssi, usb_mv. Then demonstrate duplicate, unknown-delete, capacity, and late-failure rollback. '
        'Finally mutate a live owned label and prove the earlier SimpleArray deep-copy snapshot still retains its original labels '
        'and values. Use only the public SimpleArray configuration/init/get/cget/copy/free API; do not invent append/remove/resize '
        'operations. Return the complete app files.'
    ),
    'architectural_explanation': (
        'The parent demonstrates deep-copy ownership for two fixed records. This extension uses a fixed three-slot SimpleArray '
        'whose config deep-copies and releases owned FuriStrings. A transaction copies the current logical membership into a bounded '
        'stack staging array, applies ordered insert/delete operations there (including stable compaction and reuse), and only updates '
        'the live owned strings after every operation validates. Separate failure cases prove the live set remains unchanged, while '
        'the parent snapshot proves copy independence.'
    ),
    'exact_answer_files': {'application.fam': base_files['application.fam'], 'main.c': MAIN_C},
    'initial_broken_files': {},
})
row = {
    'task_kind': 'feature_extension',
    'parent_candidate_id': parent_id,
    'transformation_description': 'Preserve the accepted deep-copy snapshot behavior and add an ordered transactional membership editor over a bounded SimpleArray: inserts, stable deletes/compaction, freed-slot reuse, validation-before-commit, and rollback on late invalid operations.',
    'base_files': base_files,
    'generator': {
        'model': 'gpt-6-luna', 'effort': 'medium', 'method': 'native_agent_authored',
        'session_id': '01a1894c-a0f5-72f0-a65a-ce26afdba55a',
    },
    'scenario': 'Atomic ordered telemetry membership edits',
    'seed': seed,
    'split': 'train',
}
RawCandidateSeed.model_validate(seed)
out = ROOT / 'batches/batch_054/train_candidates.jsonl'
out.write_text(json.dumps(row, sort_keys=True, ensure_ascii=False) + '\n')
print(out)
