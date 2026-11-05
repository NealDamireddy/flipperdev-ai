#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
typedef struct FuriMessageQueue FuriMessageQueue;
enum { CLIENTS = 2U, REQUEST_COUNT = 5U, COMMAND_COUNT = 6U, EVENT_COUNT = 6U };
enum { QUOTA_REQUEST = 1U, QUOTA_STOP = 2U };
enum { QUOTA_ACCEPTED = 1U, QUOTA_DENIED = 2U, QUOTA_UNKNOWN_CLIENT = 3U, QUOTA_STOPPED = 4U };
typedef struct { uint32_t request_id; uint32_t client_id; uint32_t amount; } Request;
typedef struct { uint32_t kind; uint32_t request_id; uint32_t client_id; uint32_t remaining; } Result;
typedef struct { uint32_t client_id; uint32_t limit; uint32_t used; } ClientQuota;
typedef struct { ClientQuota clients[CLIENTS]; uint32_t seen_mask; } QuotaLedger;
typedef struct { FuriMessageQueue* requests; FuriMessageQueue* results; QuotaLedger ledger; } WorkerContext;
static int32_t client_slot(uint32_t client_id) {
    if(client_id == 10U) { return 0; }
    if(client_id == 20U) { return 1; }
    return -1;
}
static bool account_request(QuotaLedger* ledger, const Request* request, Result* result) {
    if(ledger == NULL || request == NULL || result == NULL || request->request_id == 0U || request->request_id > REQUEST_COUNT) { return false; }
    uint32_t bit = 1U << (request->request_id - 1U);
    if((ledger->seen_mask & bit) != 0U) { return false; }
    ledger->seen_mask |= bit;
    result->request_id = request->request_id;
    result->client_id = request->client_id;
    int32_t slot = client_slot(request->client_id);
    if(slot < 0) {
        result->kind = QUOTA_UNKNOWN_CLIENT;
        result->remaining = 0U;
        return true;
    }
    ClientQuota* quota = &ledger->clients[(uint32_t)slot];
    uint32_t remaining = quota->limit - quota->used;
    if(request->amount == 0U || request->amount > remaining) {
        result->kind = QUOTA_DENIED;
        result->remaining = remaining;
        return true;
    }
    quota->used += request->amount;
    result->kind = QUOTA_ACCEPTED;
    result->remaining = quota->limit - quota->used;
    return true;
}
static void check_model(void) {
    QuotaLedger ledger = {.clients = {{.client_id = 10U, .limit = 5U}, {.client_id = 20U, .limit = 3U}}};
    Request a = {.request_id = 1U, .client_id = 10U, .amount = 3U};
    Request b = {.request_id = 2U, .client_id = 20U, .amount = 2U};
    Request too_large = {.request_id = 3U, .client_id = 10U, .amount = 3U};
    Request unknown = {.request_id = 4U, .client_id = 99U, .amount = 1U};
    Request final = {.request_id = 5U, .client_id = 20U, .amount = 1U};
    Result result = {0};
    furi_check(account_request(&ledger, &a, &result) && result.kind == QUOTA_ACCEPTED && result.remaining == 2U);
    furi_check(account_request(&ledger, &b, &result) && result.kind == QUOTA_ACCEPTED && result.remaining == 1U);
    furi_check(account_request(&ledger, &too_large, &result) && result.kind == QUOTA_DENIED && result.remaining == 2U && ledger.clients[0].used == 3U);
    furi_check(account_request(&ledger, &unknown, &result) && result.kind == QUOTA_UNKNOWN_CLIENT);
    furi_check(account_request(&ledger, &final, &result) && result.kind == QUOTA_ACCEPTED && result.remaining == 0U);
    furi_check(!account_request(&ledger, &final, &result) && ledger.clients[1].used == 3U);
    furi_check(ledger.seen_mask == 31U);
}

int main(void) { check_model(); return 0; }
