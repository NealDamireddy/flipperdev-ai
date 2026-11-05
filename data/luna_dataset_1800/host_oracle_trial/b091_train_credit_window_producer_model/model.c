#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
typedef struct FuriMessageQueue FuriMessageQueue;
enum { WINDOW = 2U, CHUNK_COUNT = 4U };
enum { CREDIT_GRANT = 1U };
typedef struct { uint32_t kind; uint32_t token; } Credit;
typedef struct { uint32_t sequence; uint32_t value; } Chunk;
typedef struct { uint32_t available; uint32_t outstanding; uint32_t consumed; } CreditWindow;
typedef struct { FuriMessageQueue* credits; FuriMessageQueue* chunks; } ProducerContext;
static const uint32_t chunk_values[CHUNK_COUNT] = {6U, 4U, 9U, 3U};
static bool grant_credit(CreditWindow* window) {
    if(window == NULL || window->available + window->outstanding >= WINDOW) { return false; }
    window->available++;
    return true;
}
static bool record_emit(CreditWindow* window) {
    if(window == NULL || window->available == 0U) { return false; }
    window->available--;
    window->outstanding++;
    return true;
}
static bool record_consume(CreditWindow* window) {
    if(window == NULL || window->outstanding == 0U) { return false; }
    window->outstanding--;
    window->consumed++;
    return true;
}
static void check_model(void) {
    CreditWindow window = {0};
    furi_check(grant_credit(&window) && grant_credit(&window));
    furi_check(!grant_credit(&window));
    furi_check(record_emit(&window) && record_emit(&window));
    furi_check(!record_emit(&window));
    furi_check(record_consume(&window) && grant_credit(&window));
    furi_check(record_emit(&window) && record_consume(&window));
    furi_check(grant_credit(&window) && record_emit(&window));
    furi_check(record_consume(&window) && record_consume(&window) && !record_consume(&window));
    uint32_t expected[CHUNK_COUNT] = {6U, 4U, 9U, 3U};
    uint32_t sum = 0U;
    for(uint32_t i = 0U; i < CHUNK_COUNT; i++) {
        furi_check(chunk_values[i] == expected[i]);
        sum += chunk_values[i];
    }
    furi_check(sum == 22U && window.consumed == CHUNK_COUNT && window.available == 0U && window.outstanding == 0U);
}

int main(void) { check_model(); return 0; }
