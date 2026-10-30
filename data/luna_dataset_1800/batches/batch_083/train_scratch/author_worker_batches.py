import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

ROOT = Path.cwd()
DATA = ROOT / 'data/luna_dataset_1800'
PROGRESS = json.load(open(DATA / 'progress.json'))
SELECTED = [json.loads(line) for line in open(DATA / PROGRESS['export'] / 'train.jsonl')]
THREAD_PARENT = next(row for row in SELECTED if row['candidate_id'] == 'b038_train_worker_atomic_validate')
QUEUE_PARENT = next(row for row in SELECTED if row['candidate_id'] == 'b002_train_mq_02')
PATHS = sorted(set(THREAD_PARENT['source_paths']) | set(QUEUE_PARENT['source_paths']))
BLOBS = dict(THREAD_PARENT['git_blob_shas'])
BLOBS.update(QUEUE_PARENT['git_blob_shas'])
SHAS = dict(THREAD_PARENT['sha256_hashes'])
SHAS.update(QUEUE_PARENT['sha256_hashes'])
BASE_META = {
    'bucket': 'B',
    'task_category': 'furi_hal_api_usage',
    'task_family': 'train_thread_worker_lifecycle',
    'origin_type': 'pinned_corpus',
    'source_repo': 'Momentum-Firmware',
    'repo_key': 'momentum',
    'source_paths': PATHS,
    'git_commit': 'd3f89dfe2ef6b01839201598e9be1590cba80322',
    'git_blob_shas': BLOBS,
    'sha256_hashes': SHAS,
    'license': 'GPL-3.0',
    'pin_version': '1',
}

APPS_083 = [
{
'id':'b083_train_worker_generation_correlated_reply',
'scenario':'bounded query/reply worker ignores stale-generation and wrong-key replies',
'prompt':'Create a complete external app with one ordinary FuriThread worker and bounded request/reply FuriMessageQueues. Queue three requests before starting the worker: generation 7 for key 4, generation 8 for key 3, and generation 8 for key 4. The worker returns a reply carrying the exact generation and key for every request. The app is waiting for generation 8/key 4; it must ignore the old-generation reply and the current-generation wrong-key reply, then accept only the matching reply with value 44. Include pure reducer checks for the stale, wrong-key, and matching cases. Configure the worker while stopped, keep both queues and its context alive until join, verify the worker return code and final selection, then free the stopped thread and queues. Do not assert scheduling order or use timeouts.',
'explanation':'The bounded queues carry immutable request/reply records, and the app reducer accepts a result only when both correlation fields match the current query. Three finite fixture requests demonstrate stale generation rejection separately from same-generation wrong-key rejection. All requests fit before start and all replies fit in the response queue, so queue capacity does not depend on worker scheduling. Context and queues survive until the finite callback is joined.',
'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { REQUEST_COUNT = 3U, WORKER_SUCCESS = 3 };

typedef struct {
    uint32_t generation;
    uint32_t key;
} QueryRequest;

typedef struct {
    uint32_t generation;
    uint32_t key;
    uint32_t value;
    int32_t status;
} QueryReply;

typedef struct {
    FuriMessageQueue* requests;
    FuriMessageQueue* replies;
} WorkerContext;

typedef struct {
    uint32_t generation;
    uint32_t key;
    uint32_t value;
    bool found;
} ReplySelection;

static bool apply_reply(ReplySelection* selection, const QueryReply* reply) {
    if(selection == NULL || reply == NULL) {
        return false;
    }
    if(reply->generation != selection->generation || reply->key != selection->key) {
        return false;
    }
    if(reply->status != 0) {
        return false;
    }
    selection->value = reply->value;
    selection->found = true;
    return true;
}

static int32_t query_worker(void* context) {
    WorkerContext* worker = context;
    furi_check(worker != NULL);
    for(uint32_t i = 0U; i < REQUEST_COUNT; i++) {
        QueryRequest request = {0};
        furi_check(furi_message_queue_get(worker->requests, &request, FuriWaitForever) == FuriStatusOk);
        QueryReply reply = {
            .generation = request.generation,
            .key = request.key,
            .value = request.key == 4U ? 44U : 33U,
            .status = 0,
        };
        furi_check(furi_message_queue_put(worker->replies, &reply, 0U) == FuriStatusOk);
    }
    return WORKER_SUCCESS;
}

static void check_reducer(void) {
    ReplySelection selection = {.generation = 8U, .key = 4U, .value = 999U, .found = false};
    QueryReply stale = {.generation = 7U, .key = 4U, .value = 41U, .status = 0};
    QueryReply wrong_key = {.generation = 8U, .key = 3U, .value = 33U, .status = 0};
    QueryReply match = {.generation = 8U, .key = 4U, .value = 44U, .status = 0};
    furi_check(!apply_reply(&selection, &stale));
    furi_check(!selection.found && selection.value == 999U);
    furi_check(!apply_reply(&selection, &wrong_key));
    furi_check(!selection.found && selection.value == 999U);
    furi_check(apply_reply(&selection, &match));
    furi_check(selection.found && selection.value == 44U);
}

int32_t b083_train_worker_generation_correlated_reply_app(void* context) {
    UNUSED(context);
    check_reducer();
    FuriMessageQueue* requests = furi_message_queue_alloc(REQUEST_COUNT, sizeof(QueryRequest));
    FuriMessageQueue* replies = furi_message_queue_alloc(REQUEST_COUNT, sizeof(QueryReply));
    QueryRequest input[REQUEST_COUNT] = {
        {.generation = 7U, .key = 4U},
        {.generation = 8U, .key = 3U},
        {.generation = 8U, .key = 4U},
    };
    for(uint32_t i = 0U; i < REQUEST_COUNT; i++) {
        furi_check(furi_message_queue_put(requests, &input[i], 0U) == FuriStatusOk);
    }
    WorkerContext worker_context = {.requests = requests, .replies = replies};
    FuriThread* worker = furi_thread_alloc();
    furi_thread_set_name(worker, "generation-query");
    furi_thread_set_stack_size(worker, 2048U);
    furi_thread_set_callback(worker, query_worker);
    furi_thread_set_context(worker, &worker_context);
    furi_thread_start(worker);

    ReplySelection selected = {.generation = 8U, .key = 4U, .value = 0U, .found = false};
    for(uint32_t i = 0U; i < REQUEST_COUNT; i++) {
        QueryReply reply = {0};
        furi_check(furi_message_queue_get(replies, &reply, FuriWaitForever) == FuriStatusOk);
        (void)apply_reply(&selected, &reply);
    }
    furi_check(furi_thread_join(worker));
    furi_check(furi_thread_get_state(worker) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(worker) == WORKER_SUCCESS);
    furi_check(selected.found && selected.value == 44U);
    furi_check(furi_message_queue_get_count(requests) == 0U);
    furi_check(furi_message_queue_get_count(replies) == 0U);
    furi_thread_free(worker);
    furi_message_queue_free(replies);
    furi_message_queue_free(requests);
    return 0;
}
'''
},
{
'id':'b083_train_worker_chunk_cancel_ack',
'scenario':'app-thread cancellation is acknowledged at a deterministic worker chunk boundary',
'prompt':'Create a complete external app whose finite worker processes one chunk only after receiving a RUN_CHUNK command. Each chunk contains two fixed values; after processing a chunk, the worker publishes a progress event and waits for the next command. Send RUN_CHUNK twice and verify the two progress acknowledgments and partial total. Then send CANCEL while the worker is waiting at the boundary; require an explicit CANCELLED event carrying the completed-chunk count and partial total, join the returned worker, verify its cancellation code, and tear down both queues only after join. The third fixed chunk must remain unprocessed. Use one-slot command/event queues with app-thread request/response handshakes so no delay or timing assertion is needed. Keep the worker context alive through join and do not use thread flags, event flags, semaphores, or service threads.',
'explanation':'The command queue is the worker’s explicit finite protocol: each RUN_CHUNK authorizes one unit, and CANCEL is acknowledged only between units. The app waits for each event before sending the next command, removing scheduler timing from the scenario. The worker returns after sending its terminal cancellation acknowledgment; all queues and callback context remain alive through join.',
'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { CHUNK_COUNT = 3U, ITEMS_PER_CHUNK = 2U, WORKER_CANCELLED = 23 };
enum { COMMAND_RUN = 1U, COMMAND_CANCEL = 2U };
enum { EVENT_PROGRESS = 1U, EVENT_CANCELLED = 2U, EVENT_COMPLETE = 3U };

typedef struct { uint32_t kind; } WorkerCommand;
typedef struct { uint32_t kind; uint32_t chunks_done; uint32_t total; } WorkerEvent;
typedef struct {
    FuriMessageQueue* commands;
    FuriMessageQueue* events;
    uint32_t chunks_done;
    uint32_t total;
} WorkerContext;

static const uint32_t chunks[CHUNK_COUNT][ITEMS_PER_CHUNK] = {
    {1U, 2U},
    {4U, 8U},
    {16U, 32U},
};

static uint32_t chunk_total(uint32_t chunk_index) {
    furi_check(chunk_index < CHUNK_COUNT);
    return chunks[chunk_index][0] + chunks[chunk_index][1];
}

typedef struct {
    uint32_t chunks_done;
    uint32_t total;
    bool terminal;
} ProtocolState;

static bool consume_worker_event(ProtocolState* state, const WorkerEvent* event) {
    if(state == NULL || event == NULL || state->terminal) {
        return false;
    }
    if(event->kind == EVENT_PROGRESS) {
        if(event->chunks_done != state->chunks_done + 1U || event->chunks_done >= CHUNK_COUNT) {
            return false;
        }
        uint32_t expected_total = state->total + chunk_total(event->chunks_done - 1U);
        if(event->total != expected_total) {
            return false;
        }
        state->chunks_done = event->chunks_done;
        state->total = event->total;
        return true;
    }
    if(event->kind == EVENT_CANCELLED) {
        if(event->chunks_done != state->chunks_done || event->total != state->total) {
            return false;
        }
        state->terminal = true;
        return true;
    }
    if(event->kind == EVENT_COMPLETE) {
        if(event->chunks_done != CHUNK_COUNT ||
           event->total != state->total + chunk_total(state->chunks_done)) {
            return false;
        }
        state->chunks_done = event->chunks_done;
        state->total = event->total;
        state->terminal = true;
        return true;
    }
    return false;
}

static int32_t chunk_worker(void* context) {
    WorkerContext* worker = context;
    furi_check(worker != NULL);
    for(;;) {
        WorkerCommand command = {0};
        furi_check(furi_message_queue_get(worker->commands, &command, FuriWaitForever) == FuriStatusOk);
        if(command.kind == COMMAND_CANCEL) {
            WorkerEvent event = {
                .kind = EVENT_CANCELLED,
                .chunks_done = worker->chunks_done,
                .total = worker->total,
            };
            furi_check(furi_message_queue_put(worker->events, &event, 0U) == FuriStatusOk);
            return WORKER_CANCELLED;
        }
        furi_check(command.kind == COMMAND_RUN);
        furi_check(worker->chunks_done < CHUNK_COUNT);
        worker->total += chunk_total(worker->chunks_done);
        worker->chunks_done++;
        uint32_t kind = worker->chunks_done == CHUNK_COUNT ? EVENT_COMPLETE : EVENT_PROGRESS;
        WorkerEvent event = {.kind = kind, .chunks_done = worker->chunks_done, .total = worker->total};
        furi_check(furi_message_queue_put(worker->events, &event, 0U) == FuriStatusOk);
        if(kind == EVENT_COMPLETE) {
            return (int32_t)worker->chunks_done;
        }
    }
}

static void send_command(FuriMessageQueue* commands, uint32_t kind) {
    WorkerCommand command = {.kind = kind};
    furi_check(furi_message_queue_put(commands, &command, 0U) == FuriStatusOk);
}

static WorkerEvent receive_event(FuriMessageQueue* events) {
    WorkerEvent event = {0};
    furi_check(furi_message_queue_get(events, &event, FuriWaitForever) == FuriStatusOk);
    return event;
}

int32_t b083_train_worker_chunk_cancel_ack_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* commands = furi_message_queue_alloc(1U, sizeof(WorkerCommand));
    FuriMessageQueue* events = furi_message_queue_alloc(1U, sizeof(WorkerEvent));
    WorkerContext worker_context = {.commands = commands, .events = events, .chunks_done = 0U, .total = 0U};
    FuriThread* worker = furi_thread_alloc();
    furi_thread_set_name(worker, "chunk-cancel");
    furi_thread_set_stack_size(worker, 2048U);
    furi_thread_set_callback(worker, chunk_worker);
    furi_thread_set_context(worker, &worker_context);
    furi_thread_start(worker);

    send_command(commands, COMMAND_RUN);
    ProtocolState protocol = {0};
    WorkerEvent first = receive_event(events);
    furi_check(consume_worker_event(&protocol, &first));
    furi_check(protocol.chunks_done == 1U && protocol.total == 3U);
    send_command(commands, COMMAND_RUN);
    WorkerEvent second = receive_event(events);
    furi_check(consume_worker_event(&protocol, &second));
    furi_check(protocol.chunks_done == 2U && protocol.total == 15U);
    send_command(commands, COMMAND_CANCEL);
    WorkerEvent cancelled = receive_event(events);
    furi_check(consume_worker_event(&protocol, &cancelled));
    furi_check(protocol.terminal && protocol.chunks_done == 2U && protocol.total == 15U);

    furi_check(furi_thread_join(worker));
    furi_check(furi_thread_get_state(worker) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(worker) == WORKER_CANCELLED);
    furi_check(worker_context.chunks_done == 2U && worker_context.total == 15U);
    furi_check(furi_message_queue_get_count(commands) == 0U);
    furi_check(furi_message_queue_get_count(events) == 0U);
    furi_thread_free(worker);
    furi_message_queue_free(events);
    furi_message_queue_free(commands);
    return 0;
}
'''
},
{
'id':'b083_train_worker_batch_end_marker',
'scenario':'finite producer sends ordered records plus an explicit terminal marker',
'prompt':'Create a complete external app with a finite worker that publishes four typed sample records followed by an explicit END marker to a bounded FuriMessageQueue. The queue capacity must fit the complete fixture, including the marker, so every producer put can use zero timeout without depending on consumer scheduling. The app consumes until END, checks each sequence number and the exact count and sum (four records, total 54), joins the worker, verifies its return code and an empty queue, then frees the stopped thread and queue. Do not infer completion from a quiet queue and do not use timing assumptions, service threads, thread flags, event flags, semaphores, or StreamBuffer.',
'explanation':'A typed terminal marker distinguishes a completed finite batch from a temporarily empty queue. The producer publishes a fixed four-record stream plus END into a queue sized for all five messages, making zero-timeout puts independent of scheduling. The consumer verifies FIFO sequence and count, then joins before inspecting worker state or freeing queue resources.',
'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { SAMPLE_COUNT = 4U, PRODUCED_COUNT = 4 };
enum { MESSAGE_SAMPLE = 1U, MESSAGE_END = 2U };

typedef struct { uint32_t kind; uint32_t sequence; uint32_t value; } StreamMessage;
typedef struct { FuriMessageQueue* output; } ProducerContext;

static const uint32_t sample_values[SAMPLE_COUNT] = {6U, 11U, 17U, 20U};

static int32_t batch_producer(void* context) {
    ProducerContext* producer = context;
    furi_check(producer != NULL);
    for(uint32_t i = 0U; i < SAMPLE_COUNT; i++) {
        StreamMessage message = {
            .kind = MESSAGE_SAMPLE,
            .sequence = i + 1U,
            .value = sample_values[i],
        };
        furi_check(furi_message_queue_put(producer->output, &message, 0U) == FuriStatusOk);
    }
    StreamMessage end = {.kind = MESSAGE_END, .sequence = SAMPLE_COUNT, .value = 0U};
    furi_check(furi_message_queue_put(producer->output, &end, 0U) == FuriStatusOk);
    return PRODUCED_COUNT;
}

static bool consume_sample(
    const StreamMessage* message,
    uint32_t* expected_sequence,
    uint32_t* count,
    uint32_t* total) {
    if(message == NULL || expected_sequence == NULL || count == NULL || total == NULL) {
        return false;
    }
    if(message->kind != MESSAGE_SAMPLE || message->sequence != *expected_sequence) {
        return false;
    }
    *total += message->value;
    (*count)++;
    (*expected_sequence)++;
    return true;
}

int32_t b083_train_worker_batch_end_marker_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* output = furi_message_queue_alloc(SAMPLE_COUNT + 1U, sizeof(StreamMessage));
    ProducerContext producer_context = {.output = output};
    FuriThread* producer = furi_thread_alloc();
    furi_thread_set_name(producer, "finite-batch");
    furi_thread_set_stack_size(producer, 2048U);
    furi_thread_set_callback(producer, batch_producer);
    furi_thread_set_context(producer, &producer_context);
    furi_thread_start(producer);

    uint32_t expected_sequence = 1U;
    uint32_t count = 0U;
    uint32_t total = 0U;
    bool ended = false;
    while(!ended) {
        StreamMessage message = {0};
        furi_check(furi_message_queue_get(output, &message, FuriWaitForever) == FuriStatusOk);
        if(message.kind == MESSAGE_END) {
            furi_check(message.sequence == SAMPLE_COUNT);
            ended = true;
        } else {
            furi_check(consume_sample(&message, &expected_sequence, &count, &total));
        }
    }

    furi_check(furi_thread_join(producer));
    furi_check(furi_thread_get_state(producer) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(producer) == PRODUCED_COUNT);
    furi_check(count == SAMPLE_COUNT && total == 54U);
    furi_check(furi_message_queue_get_count(output) == 0U);
    furi_thread_free(producer);
    furi_message_queue_free(output);
    return 0;
}
'''
},
]

APPS_085 = [
{
'id':'b085_train_worker_error_atomic_drain',
'scenario':'worker error reply with no partial result publication and app-side drain after join',
'prompt':'Create a complete external app that sends a bounded three-record command block to a finite worker. The first command is valid, the second has an unsupported opcode, and the third is valid. The worker must validate and stage the entire block privately before publishing any result. On the invalid second command, publish exactly one terminal error event identifying index 1, return the defined worker error code, and publish no partial result records. The app must receive the error, join the worker, verify the caller’s committed-output sentinels are unchanged, then drain the unconsumed third command and verify both queues are empty before freeing them and the stopped thread. Keep queues and callback context alive through join; no timed scheduling claims or held-out synchronization APIs.',
'explanation':'The worker stages decoded values locally and emits output only after all commands pass validation. The fixed malformed block fails at its second command, so the only published item is a terminal error event and the third request remains queued. The app joins before draining that remainder or freeing the context/queues, and verifies previously committed output was preserved.',
'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { COMMAND_COUNT = 3U, RESULT_CAPACITY = 4U, WORKER_BAD_COMMAND = -17 };
enum { RESULT_VALUE = 1U, RESULT_COMPLETE = 2U, RESULT_ERROR = 3U };

typedef struct { uint32_t sequence; uint32_t opcode; uint32_t operand; } Command;
typedef struct { uint32_t kind; uint32_t index; uint32_t value; int32_t error; } WorkerResult;
typedef struct { FuriMessageQueue* commands; FuriMessageQueue* results; } ValidationContext;

typedef struct { uint32_t committed[COMMAND_COUNT]; } AppOutput;

static int32_t validate_worker(void* context) {
    ValidationContext* validation = context;
    furi_check(validation != NULL);
    uint32_t staged[COMMAND_COUNT] = {0U};
    for(uint32_t i = 0U; i < COMMAND_COUNT; i++) {
        Command command = {0};
        furi_check(furi_message_queue_get(validation->commands, &command, FuriWaitForever) == FuriStatusOk);
        if(command.sequence != i + 1U || command.opcode != 1U) {
            WorkerResult error = {
                .kind = RESULT_ERROR,
                .index = i,
                .value = 0U,
                .error = WORKER_BAD_COMMAND,
            };
            furi_check(furi_message_queue_put(validation->results, &error, 0U) == FuriStatusOk);
            return WORKER_BAD_COMMAND;
        }
        staged[i] = command.operand * 2U;
    }
    for(uint32_t i = 0U; i < COMMAND_COUNT; i++) {
        WorkerResult value = {.kind = RESULT_VALUE, .index = i, .value = staged[i], .error = 0};
        furi_check(furi_message_queue_put(validation->results, &value, 0U) == FuriStatusOk);
    }
    WorkerResult complete = {.kind = RESULT_COMPLETE, .index = COMMAND_COUNT, .value = 0U, .error = 0};
    furi_check(furi_message_queue_put(validation->results, &complete, 0U) == FuriStatusOk);
    return (int32_t)COMMAND_COUNT;
}

static bool apply_value_result(AppOutput* output, const WorkerResult* result) {
    if(output == NULL || result == NULL || result->kind != RESULT_VALUE || result->index >= COMMAND_COUNT) {
        return false;
    }
    output->committed[result->index] = result->value;
    return true;
}

int32_t b085_train_worker_error_atomic_drain_app(void* context) {
    UNUSED(context);
    FuriMessageQueue* commands = furi_message_queue_alloc(COMMAND_COUNT, sizeof(Command));
    FuriMessageQueue* results = furi_message_queue_alloc(RESULT_CAPACITY, sizeof(WorkerResult));
    Command input[COMMAND_COUNT] = {
        {.sequence = 1U, .opcode = 1U, .operand = 5U},
        {.sequence = 2U, .opcode = 99U, .operand = 8U},
        {.sequence = 3U, .opcode = 1U, .operand = 9U},
    };
    for(uint32_t i = 0U; i < COMMAND_COUNT; i++) {
        furi_check(furi_message_queue_put(commands, &input[i], 0U) == FuriStatusOk);
    }
    ValidationContext validation = {.commands = commands, .results = results};
    FuriThread* worker = furi_thread_alloc();
    furi_thread_set_name(worker, "validate-command-batch");
    furi_thread_set_stack_size(worker, 2048U);
    furi_thread_set_callback(worker, validate_worker);
    furi_thread_set_context(worker, &validation);
    furi_thread_start(worker);

    AppOutput output = {.committed = {700U, 800U, 900U}};
    WorkerResult result = {0};
    furi_check(furi_message_queue_get(results, &result, FuriWaitForever) == FuriStatusOk);
    furi_check(result.kind == RESULT_ERROR && result.index == 1U && result.error == WORKER_BAD_COMMAND);
    furi_check(!apply_value_result(&output, &result));
    furi_check(furi_thread_join(worker));
    furi_check(furi_thread_get_state(worker) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(worker) == WORKER_BAD_COMMAND);
    furi_check(output.committed[0] == 700U && output.committed[1] == 800U && output.committed[2] == 900U);
    furi_check(furi_message_queue_get_count(results) == 0U);

    Command remainder = {0};
    furi_check(furi_message_queue_get(commands, &remainder, 0U) == FuriStatusOk);
    furi_check(remainder.sequence == 3U && remainder.opcode == 1U);
    furi_check(furi_message_queue_get_count(commands) == 0U);
    furi_thread_free(worker);
    furi_message_queue_free(results);
    furi_message_queue_free(commands);
    return 0;
}
'''
},
{
'id':'b085_train_worker_coalesced_progress_final',
'scenario':'best-effort progress with guaranteed terminal results for two finite jobs',
'prompt':'Create a complete external app that runs one ordinary worker over two fixed three-step jobs and publishes progress plus one final result per job through a one-slot FuriMessageQueue. Progress messages use zero-timeout puts and may be dropped when the queue is full; final messages use FuriWaitForever and must always be delivered. The app consumes messages until it has accepted both unique final job IDs, then joins and verifies totals 24 and 15, the worker return code, and an empty queue. Do not infer completion from progress count, require any particular progress messages to arrive, or assert timing. Include pure reducer checks that accept the two final events even when all progress events are absent, and reject a duplicate final ID. Keep the context and queue alive until join; no synchronization APIs other than Thread and MessageQueue.',
'explanation':'The worker coalesces advisory progress by dropping a progress event when the one-slot queue is full, while terminal job results use a blocking put and cannot be silently discarded. The app recognizes completion only from two unique final events. Its pure reducer is checked against a final-only stream, making correctness independent of how many progress messages the runtime delivered.',
'c':r'''#include <furi.h>
#include <furi/core/message_queue.h>
#include <furi/core/thread.h>
#include <stdint.h>

enum { JOB_COUNT = 2U, STEPS_PER_JOB = 3U, WORKER_COMPLETED = 2 };
enum { MESSAGE_PROGRESS = 1U, MESSAGE_FINAL = 2U };

typedef struct { uint32_t kind; uint32_t job_id; uint32_t step; uint32_t value; } JobMessage;
typedef struct { FuriMessageQueue* output; uint32_t dropped_progress; } JobContext;
typedef struct {
    uint32_t final_mask;
    uint32_t final_values[JOB_COUNT];
    uint32_t progress_seen[JOB_COUNT];
} JobSummary;

static const uint32_t job_values[JOB_COUNT][STEPS_PER_JOB] = {
    {6U, 8U, 10U},
    {3U, 5U, 7U},
};

static bool consume_job_message(JobSummary* summary, const JobMessage* message) {
    if(summary == NULL || message == NULL || message->job_id >= JOB_COUNT) {
        return false;
    }
    if(message->kind == MESSAGE_PROGRESS) {
        if((summary->final_mask & (1U << message->job_id)) != 0U) {
            return false;
        }
        if(message->step == 0U || message->step > STEPS_PER_JOB) {
            return false;
        }
        if(message->step <= summary->progress_seen[message->job_id]) {
            return false;
        }
        summary->progress_seen[message->job_id] = message->step;
        return true;
    }
    if(message->kind == MESSAGE_FINAL) {
        uint32_t bit = 1U << message->job_id;
        if((summary->final_mask & bit) != 0U || message->step != STEPS_PER_JOB) {
            return false;
        }
        summary->final_values[message->job_id] = message->value;
        summary->final_mask |= bit;
        return true;
    }
    return false;
}

static void check_final_only_reducer(void) {
    JobSummary summary = {0};
    JobMessage first = {.kind = MESSAGE_FINAL, .job_id = 0U, .step = STEPS_PER_JOB, .value = 24U};
    JobMessage second = {.kind = MESSAGE_FINAL, .job_id = 1U, .step = STEPS_PER_JOB, .value = 15U};
    furi_check(consume_job_message(&summary, &first));
    furi_check(consume_job_message(&summary, &second));
    furi_check(summary.final_mask == 3U);
    furi_check(summary.final_values[0] == 24U && summary.final_values[1] == 15U);
    furi_check(!consume_job_message(&summary, &second));
}

static int32_t run_jobs(void* context) {
    JobContext* jobs = context;
    furi_check(jobs != NULL);
    for(uint32_t job = 0U; job < JOB_COUNT; job++) {
        uint32_t total = 0U;
        for(uint32_t step = 0U; step < STEPS_PER_JOB; step++) {
            total += job_values[job][step];
            JobMessage progress = {
                .kind = MESSAGE_PROGRESS,
                .job_id = job,
                .step = step + 1U,
                .value = total,
            };
            FuriStatus status = furi_message_queue_put(jobs->output, &progress, 0U);
            if(status == FuriStatusErrorResource) {
                jobs->dropped_progress++;
            } else {
                furi_check(status == FuriStatusOk);
            }
        }
        JobMessage final = {
            .kind = MESSAGE_FINAL,
            .job_id = job,
            .step = STEPS_PER_JOB,
            .value = total,
        };
        furi_check(furi_message_queue_put(jobs->output, &final, FuriWaitForever) == FuriStatusOk);
    }
    return WORKER_COMPLETED;
}

int32_t b085_train_worker_coalesced_progress_final_app(void* context) {
    UNUSED(context);
    check_final_only_reducer();
    FuriMessageQueue* output = furi_message_queue_alloc(1U, sizeof(JobMessage));
    JobContext jobs = {.output = output, .dropped_progress = 0U};
    FuriThread* worker = furi_thread_alloc();
    furi_thread_set_name(worker, "coalesced-job-progress");
    furi_thread_set_stack_size(worker, 2048U);
    furi_thread_set_callback(worker, run_jobs);
    furi_thread_set_context(worker, &jobs);
    furi_thread_start(worker);

    JobSummary summary = {0};
    while(summary.final_mask != 3U) {
        JobMessage message = {0};
        furi_check(furi_message_queue_get(output, &message, FuriWaitForever) == FuriStatusOk);
        furi_check(consume_job_message(&summary, &message));
    }
    furi_check(furi_thread_join(worker));
    furi_check(furi_thread_get_state(worker) == FuriThreadStateStopped);
    furi_check(furi_thread_get_return_code(worker) == WORKER_COMPLETED);
    furi_check(summary.final_values[0] == 24U && summary.final_values[1] == 15U);
    furi_check(furi_message_queue_get_count(output) == 0U);
    furi_check(jobs.dropped_progress <= JOB_COUNT * STEPS_PER_JOB);
    furi_thread_free(worker);
    furi_message_queue_free(output);
    return 0;
}
'''
},
]

def write_batch(number, apps):
    batch = DATA / f'batches/batch_{number:03d}'
    path = batch / 'train_candidates.jsonl'
    with path.open('w') as handle:
        for app in apps:
            seed = dict(BASE_META)
            seed.update({
                'candidate_id': app['id'],
                'developer_prompt': app['prompt'],
                'architectural_explanation': app['explanation'],
                'exact_answer_files': {
                    'application.fam': f'''App(\n    appid="{app['id']}",\n    name="{app['id']} Worker Protocol",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{app['id']}_app",\n    stack_size=3072,\n    fap_category="Examples",\n)\n''',
                    'main.c': app['c'],
                },
                'initial_broken_files': {},
            })
            RawCandidateSeed.model_validate(seed)
            row = {
                'seed': seed,
                'split': 'train',
                'generator': {
                    'model': 'gpt-6-luna', 'effort': 'medium',
                    'method': 'native_agent_authored',
                    'session_id': '01a1894c-a0f5-72f0-a65a-ce26afdba55a',
                },
                'scenario': app['scenario'],
            }
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
    return path

for number, apps in ((83, APPS_083), (85, APPS_085)):
    path = write_batch(number, apps)
    print(path)
    print(hashlib.sha256(path.read_bytes()).hexdigest())
