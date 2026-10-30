import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

root = Path.cwd()
data = root / 'data/luna_dataset_1800'
evidence = json.load(open(data / 'train_record_api_eligibility_v1.json'))
progress = json.load(open(data / 'progress.json'))
rows = [json.loads(line) for line in open(data / progress['export'] / 'train.jsonl')]
parent = rows[0]
source_meta = evidence['pin']['sources']
source_paths = sorted(source_meta)
base_meta = {key: parent[key] for key in (
    'bucket', 'origin_type', 'source_repo', 'repo_key', 'git_commit', 'license', 'pin_version')}
base_meta.update({
    'bucket': 'B',
    'task_category': 'furi_hal_api_usage',
    'task_family': 'train_app_owned_record_lifecycle',
    'origin_type': 'pinned_corpus',
    'source_repo': 'Momentum-Firmware',
    'repo_key': 'momentum',
    'source_paths': source_paths,
    'git_commit': evidence['pin']['commit'],
    'git_blob_shas': {path: source_meta[path]['git_blob_sha'] for path in source_paths},
    'sha256_hashes': {path: source_meta[path]['sha256'] for path in source_paths},
    'license': 'GPL-3.0',
    'pin_version': '1',
})

apps = [
    {
        'id': 'b081_train_record_single_lease_lifecycle',
        'scenario': 'publish open read close destroy and caller-owned payload teardown',
        'prompt': (
            'Create a complete external app that publishes one caller-owned configuration payload '
            'under the unique app-private name "luna.b081.basic.snapshot". Under the exclusive '
            'namespace precondition, first check whether the name already exists; if it does, exit '
            'without opening or changing it. Otherwise allocate and initialize the payload, create '
            'the record, verify existence, open it only after publication, verify the borrowed '
            'pointer and fields, then close exactly once, destroy successfully, verify the name is '
            'absent, and only then free the payload. Keep create/destroy and open/close on the same '
            'app thread. Do not call internal initialization or touch system records.'
        ),
        'explanation': (
            'The app demonstrates one balanced same-thread lease on an app-owned record. It publishes '
            'before opening, uses existence only as a collision guard under an explicitly exclusive '
            'name precondition, closes before destroy, and frees its payload only after successful '
            'destroy. The record API owns its readiness flag but not the caller payload.'
        ),
        'c': r'''#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t generation;
    uint32_t entry_limit;
} ConfigSnapshot;

int32_t b081_train_record_single_lease_lifecycle_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.basic.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    ConfigSnapshot* owned = malloc(sizeof(ConfigSnapshot));
    owned->generation = 7U;
    owned->entry_limit = 24U;
    furi_record_create(record_name, owned);
    furi_check(furi_record_exists(record_name));

    ConfigSnapshot* borrowed = furi_record_open(record_name);
    furi_check(borrowed == owned);
    furi_check(borrowed->generation == 7U);
    furi_check(borrowed->entry_limit == 24U);
    furi_record_close(record_name);

    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(owned);
    return 0;
}
''',
    },
    {
        'id': 'b081_train_record_balanced_nested_leases',
        'scenario': 'nested same-thread leases keep destroy refused until every close is paired',
        'prompt': (
            'Create a complete external app that publishes an app-private counter snapshot under '
            'the unique name "luna.b081.lease.snapshot". If that name already exists, leave it '
            'untouched and exit. After publishing, open the same record twice on the app thread and '
            'verify both returned pointers identify the same payload. A destroy attempt while both '
            'leases are open must return false. Close one lease and verify destroy still returns '
            'false; close the second lease exactly once, then destroy successfully and free the '
            'caller-owned payload. Do not use a recoverable allocation-null branch, unmatched close, '
            'cross-thread access, internal initialization, or system record names.'
        ),
        'explanation': (
            'Two balanced same-thread opens make holder-count behavior observable: destroy is refused '
            'while either lease remains, then succeeds after both closes. The caller-owned payload '
            'stays alive throughout both borrows and is freed only after the registry entry is erased. '
            'The API does not underflow-check close, so every open is paired once.'
        ),
        'c': r'''#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t sample_count;
    uint32_t total;
} CounterSnapshot;

int32_t b081_train_record_balanced_nested_leases_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.lease.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    CounterSnapshot* owned = malloc(sizeof(CounterSnapshot));
    owned->sample_count = 5U;
    owned->total = 73U;
    furi_record_create(record_name, owned);

    CounterSnapshot* first = furi_record_open(record_name);
    CounterSnapshot* second = furi_record_open(record_name);
    furi_check(first == owned && second == owned);
    furi_check(first->sample_count == 5U && second->total == 73U);
    furi_check(!furi_record_destroy(record_name));
    furi_check(furi_record_exists(record_name));

    furi_record_close(record_name);
    furi_check(!furi_record_destroy(record_name));
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(owned);
    return 0;
}
''',
    },
    {
        'id': 'b081_train_record_destroy_recreate_generation',
        'scenario': 'replace a published payload only after close and successful destroy',
        'prompt': (
            'Create a complete external app that refreshes a caller-owned app-private settings '
            'snapshot named "luna.b081.refresh.snapshot". If the name exists initially, do not '
            'open or overwrite it; exit untouched. Otherwise publish generation 1, open and verify '
            'its fields, close it, destroy the record successfully, then free generation 1. Allocate '
            'and publish generation 2 under the same name, open it only after publication, verify '
            'the new fields, close exactly once, destroy successfully, verify the name is absent, '
            'and free generation 2. The two payloads must not be live under the same record name '
            'at once. Keep all lifecycle calls on the same thread and do not touch system records.'
        ),
        'explanation': (
            'The application performs an explicit destroy/recreate generation transition. Each '
            'payload is borrowed only while its one lease is open, and each caller-owned allocation '
            'is released only after its own record was successfully destroyed. This preserves the '
            'record subsystem’s ownership contract and avoids claiming automatic payload cleanup.'
        ),
        'c': r'''#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t generation;
    uint32_t active_profile;
} SettingsSnapshot;

int32_t b081_train_record_destroy_recreate_generation_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.refresh.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    SettingsSnapshot* first_owned = malloc(sizeof(SettingsSnapshot));
    first_owned->generation = 1U;
    first_owned->active_profile = 4U;
    furi_record_create(record_name, first_owned);
    SettingsSnapshot* first_borrowed = furi_record_open(record_name);
    furi_check(first_borrowed == first_owned);
    furi_check(first_borrowed->generation == 1U);
    furi_check(first_borrowed->active_profile == 4U);
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    free(first_owned);

    SettingsSnapshot* second_owned = malloc(sizeof(SettingsSnapshot));
    second_owned->generation = 2U;
    second_owned->active_profile = 9U;
    furi_record_create(record_name, second_owned);
    SettingsSnapshot* second_borrowed = furi_record_open(record_name);
    furi_check(second_borrowed == second_owned);
    furi_check(second_borrowed->generation == 2U);
    furi_check(second_borrowed->active_profile == 9U);
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(second_owned);
    return 0;
}
''',
    },
]

out = data / 'batches/batch_081/train_candidates.jsonl'
with out.open('w') as handle:
    for app in apps:
        seed = dict(base_meta)
        seed.update({
            'candidate_id': app['id'],
            'developer_prompt': app['prompt'],
            'architectural_explanation': app['explanation'],
            'exact_answer_files': {
                'application.fam': f'''App(\n    appid="{app['id']}",\n    name="{app['id']} API Lifecycle",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{app['id']}_app",\n    stack_size=1024,\n    fap_category="Examples",\n)\n''',
                'main.c': app['c'],
            },
            'initial_broken_files': {},
        })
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
            'scenario': app['scenario'],
        }
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
