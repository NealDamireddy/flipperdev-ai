#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
enum { WORKERS=2U, DONE=1U, STOPPED=2U };
typedef struct { uint32_t kind; uint32_t worker_id; uint32_t job_id; uint32_t value; } Event;
typedef struct { uint32_t job_mask; uint32_t stop_mask; uint32_t values[WORKERS]; } Summary;
static const uint32_t job_ids[WORKERS]={40U,10U};
static bool collect(Summary* s,const Event* e) {
    if(s==NULL || e==NULL || e->worker_id>=WORKERS) { return false; }
    if(e->kind==DONE) {
        uint32_t slot=WORKERS; for(uint32_t i=0U;i<WORKERS;i++) { if(job_ids[i]==e->job_id) { slot=i; break; } }
        if(slot>=WORKERS || slot!=e->worker_id || (s->job_mask&(1U<<slot))!=0U) { return false; }
        s->values[slot]=e->value; s->job_mask|=1U<<slot; return true;
    }
    if(e->kind==STOPPED) {
        uint32_t bit=1U<<e->worker_id; if((s->stop_mask&bit)!=0U || e->job_id!=0U || e->value!=1U) { return false; }
        s->stop_mask|=bit; return true;
    }
    return false;
}

int main(void) { Summary s={0}; Event b={.kind=DONE,.worker_id=1U,.job_id=10U,.value=24U},a={.kind=DONE,.worker_id=0U,.job_id=40U,.value=11U},sb={.kind=STOPPED,.worker_id=1U,.value=1U},sa={.kind=STOPPED,.worker_id=0U,.value=1U}; if(!collect(&s,&b)||!collect(&s,&sb)||!collect(&s,&a)||!collect(&s,&sa))return 1; if(s.job_mask!=3U||s.stop_mask!=3U||s.values[0]!=11U||s.values[1]!=24U)return 2; if(collect(&s,&a))return 3; return 0; }
