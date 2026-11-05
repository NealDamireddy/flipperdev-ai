#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
typedef struct FuriMessageQueue FuriMessageQueue;
enum { TOTAL_CHUNKS = 4U, FIRST_COMMANDS = 4U, SECOND_COMMANDS = 5U };
enum { TRANSFER_START = 1U, TRANSFER_DATA = 2U, TRANSFER_PAUSE = 3U, TRANSFER_RESUME = 4U, TRANSFER_FINISH = 5U };
enum { RESULT_ACCEPTED = 1U, RESULT_REJECTED = 2U, RESULT_CHECKPOINT = 3U, RESULT_COMPLETE = 4U };
typedef struct { uint32_t kind; uint32_t transfer_id; uint32_t sequence; uint32_t value; uint32_t checksum; } TransferCommand;
typedef struct { uint32_t kind; uint32_t transfer_id; uint32_t next_sequence; uint32_t checksum; } TransferResult;
typedef struct { bool active; bool paused; uint32_t transfer_id; uint32_t next_sequence; uint32_t checksum; } TransferState;
typedef struct { FuriMessageQueue* commands; FuriMessageQueue* results; TransferState* state; uint32_t command_count; } TransferWorkerContext;
static bool apply_transfer(TransferState* state, const TransferCommand* command, TransferResult* result) {
    if(state == NULL || command == NULL || result == NULL) { return false; }
    result->kind = RESULT_REJECTED;
    result->transfer_id = command->transfer_id;
    result->next_sequence = state->next_sequence;
    result->checksum = state->checksum;
    if(command->kind == TRANSFER_START) {
        if(state->active || command->transfer_id == 0U || command->sequence != 0U) { return true; }
        state->active = true;
        state->paused = false;
        state->transfer_id = command->transfer_id;
        state->next_sequence = 0U;
        state->checksum = 0U;
        result->kind = RESULT_ACCEPTED;
        result->next_sequence = 0U;
        result->checksum = 0U;
        return true;
    }
    if(!state->active || command->transfer_id != state->transfer_id) { return true; }
    if(command->kind == TRANSFER_DATA) {
        if(state->paused || command->sequence != state->next_sequence || command->sequence >= TOTAL_CHUNKS) { return true; }
        state->checksum += command->value;
        state->next_sequence++;
        result->kind = RESULT_ACCEPTED;
        result->next_sequence = state->next_sequence;
        result->checksum = state->checksum;
        return true;
    }
    if(command->kind == TRANSFER_PAUSE) {
        if(state->paused) { return true; }
        state->paused = true;
        result->kind = RESULT_CHECKPOINT;
        result->next_sequence = state->next_sequence;
        result->checksum = state->checksum;
        return true;
    }
    if(command->kind == TRANSFER_RESUME) {
        if(!state->paused || command->sequence != state->next_sequence || command->checksum != state->checksum) { return true; }
        state->paused = false;
        result->kind = RESULT_ACCEPTED;
        result->next_sequence = state->next_sequence;
        result->checksum = state->checksum;
        return true;
    }
    if(command->kind == TRANSFER_FINISH) {
        if(state->paused || state->next_sequence != TOTAL_CHUNKS || state->checksum != 29U) { return true; }
        state->active = false;
        result->kind = RESULT_COMPLETE;
        result->next_sequence = state->next_sequence;
        result->checksum = state->checksum;
        return true;
    }
    return true;
}
static void check_model(void) {
    TransferState state = {0};
    TransferResult result = {0};
    TransferCommand start = {.kind = TRANSFER_START, .transfer_id = 44U};
    furi_check(apply_transfer(&state, &start, &result) && result.kind == RESULT_ACCEPTED);
    TransferCommand data0 = {.kind = TRANSFER_DATA, .transfer_id = 44U, .sequence = 0U, .value = 3U};
    TransferCommand data1 = {.kind = TRANSFER_DATA, .transfer_id = 44U, .sequence = 1U, .value = 5U};
    furi_check(apply_transfer(&state, &data0, &result) && result.kind == RESULT_ACCEPTED);
    furi_check(apply_transfer(&state, &data1, &result) && result.checksum == 8U);
    TransferCommand pause = {.kind = TRANSFER_PAUSE, .transfer_id = 44U};
    furi_check(apply_transfer(&state, &pause, &result) && result.kind == RESULT_CHECKPOINT && state.paused);
    TransferCommand wrong = {.kind = TRANSFER_RESUME, .transfer_id = 45U, .sequence = 2U, .checksum = 8U};
    furi_check(apply_transfer(&state, &wrong, &result) && result.kind == RESULT_REJECTED && state.paused && state.next_sequence == 2U);
    TransferCommand stale = {.kind = TRANSFER_RESUME, .transfer_id = 44U, .sequence = 1U, .checksum = 8U};
    furi_check(apply_transfer(&state, &stale, &result) && result.kind == RESULT_REJECTED && state.paused);
    TransferCommand resume = {.kind = TRANSFER_RESUME, .transfer_id = 44U, .sequence = 2U, .checksum = 8U};
    furi_check(apply_transfer(&state, &resume, &result) && result.kind == RESULT_ACCEPTED && !state.paused);
    TransferCommand data2 = {.kind = TRANSFER_DATA, .transfer_id = 44U, .sequence = 2U, .value = 8U};
    TransferCommand data3 = {.kind = TRANSFER_DATA, .transfer_id = 44U, .sequence = 3U, .value = 13U};
    furi_check(apply_transfer(&state, &data2, &result) && result.next_sequence == 3U && result.checksum == 16U);
    furi_check(apply_transfer(&state, &data3, &result) && result.next_sequence == 4U && result.checksum == 29U);
    TransferCommand finish = {.kind = TRANSFER_FINISH, .transfer_id = 44U};
    furi_check(apply_transfer(&state, &finish, &result) && result.kind == RESULT_COMPLETE && !state.active);
}

int main(void) { check_model(); return 0; }
