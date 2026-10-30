#include <furi.h>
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
