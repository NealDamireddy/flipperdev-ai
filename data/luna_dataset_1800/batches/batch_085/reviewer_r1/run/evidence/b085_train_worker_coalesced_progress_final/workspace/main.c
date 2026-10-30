#include <furi.h>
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
