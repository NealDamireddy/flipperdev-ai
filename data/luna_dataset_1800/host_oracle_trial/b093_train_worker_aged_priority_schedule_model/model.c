#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
typedef struct FuriMessageQueue FuriMessageQueue;
enum { MAX_JOBS = 5U, ADD_COMMANDS = 5U, SCRIPT_LENGTH = 10U, DISPATCH_COUNT = 5U, MAX_PRIORITY = 3U };
enum { SCHEDULER_ADD = 1U, SCHEDULER_DISPATCH = 2U };
typedef struct { uint32_t id; uint32_t priority; uint32_t age; uint32_t arrival; } Job;
typedef struct { Job jobs[MAX_JOBS]; uint32_t count; uint32_t next_arrival; } Scheduler;
typedef struct { uint32_t kind; uint32_t id; uint32_t priority; } Command;
typedef struct { uint32_t id; uint32_t effective_priority; } Dispatch;
typedef struct { FuriMessageQueue* commands; FuriMessageQueue* dispatches; Scheduler scheduler; } WorkerContext;
static bool add_job(Scheduler* scheduler, uint32_t id, uint32_t priority) {
    if(scheduler == NULL || id == 0U || priority > MAX_PRIORITY || scheduler->count >= MAX_JOBS) { return false; }
    for(uint32_t i = 0U; i < scheduler->count; i++) {
        if(scheduler->jobs[i].id == id) { return false; }
    }
    Job* job = &scheduler->jobs[scheduler->count];
    job->id = id;
    job->priority = priority;
    job->age = 0U;
    job->arrival = scheduler->next_arrival++;
    scheduler->count++;
    return true;
}
static bool take_next(Scheduler* scheduler, Dispatch* dispatch) {
    if(scheduler == NULL || dispatch == NULL || scheduler->count == 0U) { return false; }
    uint32_t best = 0U;
    for(uint32_t i = 1U; i < scheduler->count; i++) {
        uint32_t score = scheduler->jobs[i].priority + scheduler->jobs[i].age;
        uint32_t best_score = scheduler->jobs[best].priority + scheduler->jobs[best].age;
        if(score > best_score || (score == best_score && scheduler->jobs[i].arrival < scheduler->jobs[best].arrival)) { best = i; }
    }
    dispatch->id = scheduler->jobs[best].id;
    dispatch->effective_priority = scheduler->jobs[best].priority + scheduler->jobs[best].age;
    for(uint32_t i = 0U; i < scheduler->count; i++) {
        if(i != best && scheduler->jobs[i].age < MAX_JOBS) { scheduler->jobs[i].age++; }
    }
    for(uint32_t i = best + 1U; i < scheduler->count; i++) {
        scheduler->jobs[i - 1U] = scheduler->jobs[i];
    }
    scheduler->count--;
    return true;
}
static void check_model(void) {
    Scheduler scheduler = {0};
    Dispatch dispatch = {0};
    furi_check(add_job(&scheduler, 1U, 0U));
    furi_check(!add_job(&scheduler, 1U, 3U));
    furi_check(add_job(&scheduler, 101U, 3U) && take_next(&scheduler, &dispatch) && dispatch.id == 101U && dispatch.effective_priority == 3U);
    furi_check(add_job(&scheduler, 102U, 3U) && take_next(&scheduler, &dispatch) && dispatch.id == 102U && dispatch.effective_priority == 3U);
    furi_check(add_job(&scheduler, 103U, 3U) && take_next(&scheduler, &dispatch) && dispatch.id == 103U && dispatch.effective_priority == 3U);
    furi_check(add_job(&scheduler, 104U, 3U) && take_next(&scheduler, &dispatch) && dispatch.id == 1U && dispatch.effective_priority == 3U);
    furi_check(take_next(&scheduler, &dispatch) && dispatch.id == 104U && dispatch.effective_priority == 4U);
    furi_check(!take_next(&scheduler, &dispatch));
}

int main(void) { check_model(); return 0; }
