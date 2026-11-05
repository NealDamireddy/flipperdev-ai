#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
typedef struct FuriMessageQueue FuriMessageQueue;
enum { CACHE_SIZE = 2U, REQUEST_COUNT = 6U, COMMAND_COUNT = 7U, EVENT_COUNT = 7U };
enum { COMMAND_APPLY = 1U, COMMAND_STOP = 2U };
enum { REPLY_EXECUTED = 1U, REPLY_REPLAYED = 2U, REPLY_CONFLICT = 3U, REPLY_STOPPED = 4U };
typedef struct { uint32_t kind; uint32_t request_id; uint32_t left; uint32_t right; } Request;
typedef struct { uint32_t kind; uint32_t request_id; uint32_t value; uint32_t executed; } Reply;
typedef struct { bool valid; uint32_t request_id; uint32_t left; uint32_t right; uint32_t value; } CacheEntry;
typedef struct { CacheEntry entries[CACHE_SIZE]; uint32_t next_slot; uint32_t executions; } ReplyCache;
typedef struct { FuriMessageQueue* requests; FuriMessageQueue* replies; ReplyCache cache; } WorkerContext;
static Reply process_request(ReplyCache* cache, const Request* request) {
    Reply reply = {.kind = REPLY_CONFLICT, .request_id = request == NULL ? 0U : request->request_id};
    if(cache == NULL || request == NULL || request->kind != COMMAND_APPLY || request->request_id == 0U) { return reply; }
    for(uint32_t i = 0U; i < CACHE_SIZE; i++) {
        CacheEntry* entry = &cache->entries[i];
        if(entry->valid && entry->request_id == request->request_id) {
            if(entry->left != request->left || entry->right != request->right) { return reply; }
            reply.kind = REPLY_REPLAYED;
            reply.value = entry->value;
            return reply;
        }
    }
    if(UINT32_MAX - request->left < request->right) { return reply; }
    uint32_t value = request->left + request->right;
    CacheEntry* target = &cache->entries[cache->next_slot];
    target->valid = true;
    target->request_id = request->request_id;
    target->left = request->left;
    target->right = request->right;
    target->value = value;
    cache->next_slot = (cache->next_slot + 1U) % CACHE_SIZE;
    cache->executions++;
    reply.kind = REPLY_EXECUTED;
    reply.value = value;
    reply.executed = 1U;
    return reply;
}
static void check_model(void) {
    ReplyCache cache = {0};
    Request first = {.kind = COMMAND_APPLY, .request_id = 10U, .left = 3U, .right = 4U};
    Reply result = process_request(&cache, &first);
    furi_check(result.kind == REPLY_EXECUTED && result.value == 7U && result.executed == 1U);
    result = process_request(&cache, &first);
    furi_check(result.kind == REPLY_REPLAYED && result.value == 7U && result.executed == 0U);
    Request conflict = {.kind = COMMAND_APPLY, .request_id = 10U, .left = 9U, .right = 1U};
    result = process_request(&cache, &conflict);
    furi_check(result.kind == REPLY_CONFLICT && cache.executions == 1U);
    Request second = {.kind = COMMAND_APPLY, .request_id = 20U, .left = 10U, .right = 1U};
    Request third = {.kind = COMMAND_APPLY, .request_id = 30U, .left = 6U, .right = 8U};
    furi_check(process_request(&cache, &second).value == 11U);
    furi_check(process_request(&cache, &third).value == 14U);
    Request after_eviction = {.kind = COMMAND_APPLY, .request_id = 10U, .left = 1U, .right = 2U};
    result = process_request(&cache, &after_eviction);
    furi_check(result.kind == REPLY_EXECUTED && result.value == 3U && cache.executions == 4U);
    Request overflow = {.kind = COMMAND_APPLY, .request_id = 40U, .left = UINT32_MAX, .right = 1U};
    result = process_request(&cache, &overflow);
    furi_check(result.kind == REPLY_CONFLICT && cache.executions == 4U);
}

int main(void) { check_model(); return 0; }
