#include <stddef.h>
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#define furi_check(x) assert(x)
enum { CHUNK_COUNT = 3U, ITEMS_PER_CHUNK = 2U, WORKER_CANCELLED = 23 };
enum { COMMAND_RUN = 1U, COMMAND_CANCEL = 2U };
enum { EVENT_PROGRESS = 1U, EVENT_CANCELLED = 2U, EVENT_COMPLETE = 3U };

typedef struct { uint32_t kind; } WorkerCommand;
typedef struct { uint32_t kind; uint32_t chunks_done; uint32_t total; } WorkerEvent;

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
int main(void) {
    ProtocolState s={0};
    WorkerEvent p1={.kind=EVENT_PROGRESS,.chunks_done=1U,.total=3U};
    WorkerEvent p2={.kind=EVENT_PROGRESS,.chunks_done=2U,.total=15U};
    WorkerEvent cancel={.kind=EVENT_CANCELLED,.chunks_done=2U,.total=15U};
    if(!consume_worker_event(&s,&p1)||s.total!=3U) return 1;
    if(!consume_worker_event(&s,&p2)||s.total!=15U) return 2;
    if(!consume_worker_event(&s,&cancel)||!s.terminal||s.chunks_done!=2U) return 3;
    if(consume_worker_event(&s,&p2)) return 4;
    return 0;
}
