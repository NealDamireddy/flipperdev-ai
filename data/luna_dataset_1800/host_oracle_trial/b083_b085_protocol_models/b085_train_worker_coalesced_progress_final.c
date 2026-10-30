#include <stddef.h>
#include <stdbool.h>
#include <stdint.h>
enum { JOB_COUNT=2U, STEPS_PER_JOB=3U };
enum { MESSAGE_PROGRESS=1U, MESSAGE_FINAL=2U };
typedef struct { uint32_t kind; uint32_t job_id; uint32_t step; uint32_t value; } JobMessage;typedef struct {
    uint32_t final_mask;
    uint32_t final_values[JOB_COUNT];
    uint32_t progress_seen[JOB_COUNT];
} JobSummary;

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
int main(void) {
    JobSummary s={0};
    JobMessage final0={.kind=MESSAGE_FINAL,.job_id=0U,.step=3U,.value=24U};
    JobMessage final1={.kind=MESSAGE_FINAL,.job_id=1U,.step=3U,.value=15U};
    if(!consume_job_message(&s,&final0)||!consume_job_message(&s,&final1)) return 1;
    if(s.final_mask!=3U||s.final_values[0]!=24U||s.final_values[1]!=15U) return 2;
    if(consume_job_message(&s,&final1)) return 3;
    JobSummary p={0};
    JobMessage progress={.kind=MESSAGE_PROGRESS,.job_id=0U,.step=2U,.value=14U};
    JobMessage stale_progress={.kind=MESSAGE_PROGRESS,.job_id=0U,.step=1U,.value=6U};
    if(!consume_job_message(&p,&progress)||consume_job_message(&p,&stale_progress)) return 4;
    return 0;
}
