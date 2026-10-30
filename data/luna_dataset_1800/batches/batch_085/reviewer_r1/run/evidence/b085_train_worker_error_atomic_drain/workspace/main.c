#include <furi.h>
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
