#include <furi.h>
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
