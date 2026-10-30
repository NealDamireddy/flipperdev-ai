import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
BATCH = ROOT / 'data/luna_dataset_1800/batches/batch_017'
SOURCE = ROOT / 'data/luna_dataset_1800/batches/batch_001/holdout_candidates.jsonl'
NATIVE_ID = '01a1894c-d5ec-71e3-b62a-5a5886052e9c'

cases = [
    {
        'id': 'b017_val_semaphore_01',
        'scenario': 'single_slot_producer_consumer_exchange',
        'prompt': 'Build a standalone external app with one worker producing three ordered values into a single-slot handoff. Use two semaphores: one free-slot token initially available and one item token initially empty. The worker must acquire a free slot before writing the next value and then publish one item token; the entry point consumes each item, validates the sequence, and returns the slot. Join the worker before freeing either semaphore, then verify the slot is available and no item remains. Do not rely on timing or scheduling order.',
        'why': 'Exercises a bounded single-slot producer/consumer protocol: distinct empty/full semaphores transfer ownership of the shared value, and the consumer returns capacity only after reading it.',
        'code': '''#include <furi.h>

typedef struct {
    FuriSemaphore* slot_free;
    FuriSemaphore* item_ready;
    uint32_t item;
    int32_t result;
} Handoff;

static int32_t producer(void* context) {
    Handoff* h = context;
    for(uint32_t i = 0U; i < 3U; ++i) {
        if(furi_semaphore_acquire(h->slot_free, FuriWaitForever) != FuriStatusOk) return 1;
        h->item = 40U + i;
        if(furi_semaphore_release(h->item_ready) != FuriStatusOk) return 2;
    }
    return 0;
}

int32_t b017_val_semaphore_01_main(void* context) {
    UNUSED(context);
    Handoff h = {0};
    h.slot_free = furi_semaphore_alloc(1U, 1U);
    h.item_ready = furi_semaphore_alloc(1U, 0U);
    furi_check(h.slot_free && h.item_ready);
    FuriThread* worker = furi_thread_alloc_ex("SlotProducer", 1024U, producer, &h);
    furi_check(worker);
    furi_thread_start(worker);
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_check(furi_semaphore_acquire(h.item_ready, FuriWaitForever) == FuriStatusOk);
        furi_check(h.item == 40U + i);
        furi_check(furi_semaphore_release(h.slot_free) == FuriStatusOk);
    }
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(h.slot_free) == 1U);
    furi_check(furi_semaphore_get_count(h.item_ready) == 0U);
    furi_thread_free(worker);
    furi_semaphore_free(h.item_ready);
    furi_semaphore_free(h.slot_free);
    return 0;
}
''',
    },
    {
        'id': 'b017_val_semaphore_02',
        'scenario': 'worker_request_ack_rendezvous',
        'prompt': 'Build a standalone external app where a worker posts a ready/request token and then waits for an acknowledgement token before returning. The entry point must wait for the request, publish exactly one acknowledgement, join the worker, check its return code, and free both semaphores only after the worker has stopped. Use zero-initialized binary semaphores and no timing assumptions.',
        'why': 'Tests a two-way request/acknowledgement rendezvous with separate one-token directions; the worker cannot complete until the entry point observes the request and acknowledges it.',
        'code': '''#include <furi.h>

typedef struct {
    FuriSemaphore* request;
    FuriSemaphore* acknowledgement;
} Rendezvous;

static int32_t rendezvous_worker(void* context) {
    Rendezvous* r = context;
    if(furi_semaphore_release(r->request) != FuriStatusOk) return 1;
    return furi_semaphore_acquire(r->acknowledgement, FuriWaitForever) == FuriStatusOk ? 0 : 2;
}

int32_t b017_val_semaphore_02_main(void* context) {
    UNUSED(context);
    Rendezvous r = {0};
    r.request = furi_semaphore_alloc(1U, 0U);
    r.acknowledgement = furi_semaphore_alloc(1U, 0U);
    furi_check(r.request && r.acknowledgement);
    FuriThread* worker = furi_thread_alloc_ex("RequestWorker", 1024U, rendezvous_worker, &r);
    furi_check(worker);
    furi_thread_start(worker);
    furi_check(furi_semaphore_acquire(r.request, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_semaphore_release(r.acknowledgement) == FuriStatusOk);
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(r.request) == 0U);
    furi_check(furi_semaphore_get_count(r.acknowledgement) == 0U);
    furi_thread_free(worker);
    furi_semaphore_free(r.acknowledgement);
    furi_semaphore_free(r.request);
    return 0;
}
''',
    },
    {
        'id': 'b017_val_semaphore_03',
        'scenario': 'counting_semaphore_worker_completion_fanin',
        'prompt': 'Build a standalone external app that starts three finite worker threads. Each worker writes its own result slot and then releases exactly one token to a counting completion semaphore initialized empty with capacity three. The entry point acquires three completion tokens, joins every worker, checks all callback return codes and result slots, then frees threads and the semaphore. Do not require a particular worker completion order.',
        'why': 'Exercises a counting semaphore as a fan-in completion gate: each independent worker contributes one token, while result slots remain disjoint and are inspected only after completion and join.',
        'code': '''#include <furi.h>

typedef struct {
    FuriSemaphore* completed;
    uint32_t* result;
    uint32_t value;
} WorkerContext;

static int32_t completion_worker(void* context) {
    WorkerContext* w = context;
    *w->result = w->value * 3U + 1U;
    return furi_semaphore_release(w->completed) == FuriStatusOk ? 0 : 1;
}

int32_t b017_val_semaphore_03_main(void* context) {
    UNUSED(context);
    FuriSemaphore* completed = furi_semaphore_alloc(3U, 0U);
    furi_check(completed);
    uint32_t results[3] = {0U, 0U, 0U};
    WorkerContext contexts[3] = {
        {.completed = completed, .result = &results[0], .value = 2U},
        {.completed = completed, .result = &results[1], .value = 5U},
        {.completed = completed, .result = &results[2], .value = 8U},
    };
    FuriThread* workers[3] = {0};
    for(uint32_t i = 0U; i < 3U; ++i) {
        workers[i] = furi_thread_alloc_ex("FanInWorker", 1024U, completion_worker, &contexts[i]);
        furi_check(workers[i]);
        furi_thread_start(workers[i]);
    }
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_check(furi_semaphore_acquire(completed, FuriWaitForever) == FuriStatusOk);
    }
    for(uint32_t i = 0U; i < 3U; ++i) {
        furi_thread_join(workers[i]);
        furi_check(furi_thread_get_return_code(workers[i]) == 0);
        furi_thread_free(workers[i]);
    }
    furi_check(results[0] == 7U && results[1] == 16U && results[2] == 25U);
    furi_check(furi_semaphore_get_count(completed) == 0U);
    furi_semaphore_free(completed);
    return 0;
}
''',
    },
    {
        'id': 'b017_val_semaphore_04',
        'scenario': 'binary_semaphore_critical_section_shared_counter',
        'prompt': 'Build a standalone external app that initializes a binary semaphore as an available lock and starts two workers sharing one counter. Each worker must acquire the semaphore before incrementing the shared counter for a fixed finite loop, and release it before continuing. Join both workers before checking the final total; check callback status and free both thread objects and the semaphore. Do not infer or assert fairness or execution order.',
        'why': 'Uses the binary semaphore to protect a shared read-modify-write operation across worker threads, then checks the aggregate only after both joins establish completion.',
        'code': '''#include <furi.h>

typedef struct {
    FuriSemaphore* lock;
    uint32_t* counter;
    uint32_t iterations;
} CounterWorker;

static int32_t counter_worker(void* context) {
    CounterWorker* w = context;
    for(uint32_t i = 0U; i < w->iterations; ++i) {
        if(furi_semaphore_acquire(w->lock, FuriWaitForever) != FuriStatusOk) return 1;
        *w->counter += 1U;
        if(furi_semaphore_release(w->lock) != FuriStatusOk) return 2;
    }
    return 0;
}

int32_t b017_val_semaphore_04_main(void* context) {
    UNUSED(context);
    FuriSemaphore* lock = furi_semaphore_alloc(1U, 1U);
    furi_check(lock);
    uint32_t counter = 0U;
    CounterWorker contexts[2] = {
        {.lock = lock, .counter = &counter, .iterations = 12U},
        {.lock = lock, .counter = &counter, .iterations = 12U},
    };
    FuriThread* workers[2] = {0};
    for(uint32_t i = 0U; i < 2U; ++i) {
        workers[i] = furi_thread_alloc_ex("CounterWorker", 1024U, counter_worker, &contexts[i]);
        furi_check(workers[i]);
        furi_thread_start(workers[i]);
    }
    for(uint32_t i = 0U; i < 2U; ++i) {
        furi_thread_join(workers[i]);
        furi_check(furi_thread_get_return_code(workers[i]) == 0);
        furi_thread_free(workers[i]);
    }
    furi_check(counter == 24U);
    furi_check(furi_semaphore_get_count(lock) == 1U);
    furi_semaphore_free(lock);
    return 0;
}
''',
    },
    {
        'id': 'b017_val_semaphore_05',
        'scenario': 'bounded_resource_pool_permit_handoff',
        'prompt': 'Build a standalone external app modeling two identical resource slots with a counting semaphore initialized to two. The entry point first acquires both permits and confirms none are available. Then start one worker that posts a ready token and waits indefinitely for a pool permit; after receiving ready, the entry point returns exactly one permit. The worker must acquire and return that permit, then signal completion. Wait for completion and join before returning the entry point’s other permit, verify the pool is full again, and free threads and semaphores. Avoid timing-based claims.',
        'why': 'Shows permit ownership across a bounded pool: main holds both resources, a worker announces it is ready to request one, and returning one permit enables the worker to borrow and return exactly that resource.',
        'code': '''#include <furi.h>

typedef struct {
    FuriSemaphore* pool;
    FuriSemaphore* ready;
    FuriSemaphore* completed;
} PoolWorker;

static int32_t pool_worker(void* context) {
    PoolWorker* w = context;
    if(furi_semaphore_release(w->ready) != FuriStatusOk) return 1;
    if(furi_semaphore_acquire(w->pool, FuriWaitForever) != FuriStatusOk) return 2;
    if(furi_semaphore_release(w->pool) != FuriStatusOk) return 3;
    return furi_semaphore_release(w->completed) == FuriStatusOk ? 0 : 4;
}

int32_t b017_val_semaphore_05_main(void* context) {
    UNUSED(context);
    PoolWorker w = {0};
    w.pool = furi_semaphore_alloc(2U, 2U);
    w.ready = furi_semaphore_alloc(1U, 0U);
    w.completed = furi_semaphore_alloc(1U, 0U);
    furi_check(w.pool && w.ready && w.completed);
    furi_check(furi_semaphore_acquire(w.pool, 0U) == FuriStatusOk);
    furi_check(furi_semaphore_acquire(w.pool, 0U) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 0U);
    PoolWorker* context_ptr = &w;
    FuriThread* worker = furi_thread_alloc_ex("PoolWorker", 1024U, pool_worker, context_ptr);
    furi_check(worker);
    furi_thread_start(worker);
    furi_check(furi_semaphore_acquire(w.ready, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 0U);
    furi_check(furi_semaphore_release(w.pool) == FuriStatusOk);
    furi_check(furi_semaphore_acquire(w.completed, FuriWaitForever) == FuriStatusOk);
    furi_thread_join(worker);
    furi_check(furi_thread_get_return_code(worker) == 0);
    furi_check(furi_semaphore_get_count(w.pool) == 1U);
    furi_thread_free(worker);
    furi_check(furi_semaphore_release(w.pool) == FuriStatusOk);
    furi_check(furi_semaphore_get_count(w.pool) == 2U);
    furi_semaphore_free(w.completed);
    furi_semaphore_free(w.ready);
    furi_semaphore_free(w.pool);
    return 0;
}
''',
    },
]

base = json.loads(next(line for line in SOURCE.read_text().splitlines() if json.loads(line)['id'] == 'b001_val_semaphore_01'))['seed']
rows = []
for i, case in enumerate(cases, 1):
    seed = copy.deepcopy(base)
    seed['candidate_id'] = case['id']
    seed['developer_prompt'] = case['prompt']
    seed['architectural_explanation'] = case['why']
    seed['exact_answer_files'] = {
        'main.c': case['code'],
        'application.fam': f'App(\n    appid="{case["id"]}",\n    name="Semaphore Concurrency {i}",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{case["id"]}_main",\n)\n',
    }
    seed['initial_broken_files'] = {}
    rows.append({
        'id': case['id'],
        'seed': seed,
        'split': 'validation',
        'generator': {'model': 'gpt-6-luna', 'effort': 'medium', 'method': 'native_agent_authored', 'session_id': NATIVE_ID},
        'scenario': case['scenario'],
    })
BATCH.joinpath('holdout_candidates.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in rows))

# Thread APIs and the wait constant support task implementation but remain incidental;
# semaphore remains the sole assigned target family.
thread_paths = ['furi/core/thread.h', 'furi/core/thread.c', 'furi/core/base.h']
thread_src = ROOT / 'Momentum-Firmware'
import hashlib, subprocess
blob = {}
hashes = {}
for rel in thread_paths:
    blob[rel] = subprocess.check_output(['git', '-C', str(thread_src), 'rev-parse', f'HEAD:{rel}'], text=True).strip()
    hashes[rel] = hashlib.sha256((thread_src / rel).read_bytes()).hexdigest()
api_path = thread_src / 'targets/f7/api_symbols.csv'
api_blob = subprocess.check_output(['git', '-C', str(thread_src), 'rev-parse', 'HEAD:targets/f7/api_symbols.csv'], text=True).strip()
api_hash = hashlib.sha256(api_path.read_bytes()).hexdigest()
api = {}
for line in api_path.read_text().splitlines():
    fields = line.split(',')
    if len(fields) >= 4:
        api[fields[2]] = {'name': fields[2], 'kind': fields[0], 'status': fields[1], 'signature': ','.join(fields[3:])}
used = ['furi_thread_alloc_ex', 'furi_thread_start', 'furi_thread_join', 'furi_thread_get_return_code', 'furi_thread_free']
BATCH.joinpath('supporting_dependencies.json').write_text(json.dumps({
    'schema_version': 1,
    'candidate_batch': 'batch_017',
    'target_family': 'v2_furi_semaphore_capacity',
    'target_source_paths': ['furi/core/semaphore.h', 'furi/core/semaphore.c'],
    'supporting_dependencies': [{
        'dependency': 'FuriThread',
        'target_family_assignment': None,
        'direct_candidate_role': 'bounded worker execution and join for semaphore coordination workflows only; no thread API is a target family',
        'source_files': {rel: {'git_blob_sha': blob[rel], 'sha256': hashes[rel], 'license': 'GPL-3.0', 'role': 'supporting thread lifecycle API only'} for rel in thread_paths},
        'sdk_oracle': {'path': 'targets/f7/api_symbols.csv', 'git_blob_sha': api_blob, 'sha256': api_hash},
        'sdk_symbols': [api[name] for name in used],
        'wait_constant': {'name': 'FuriWaitForever', 'source_path': 'furi/core/base.h', 'source_sha256': hashes['furi/core/base.h'], 'value': '0xFFFFFFFFU'},
    }],
}, indent=2) + '\n')
