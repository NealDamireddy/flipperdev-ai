#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(x) assert(x)
enum { WORKER_REPLY_SUCCESS = 0U, TRANSIENT = 1U, PERMANENT = 2U };
enum { IGNORE = 0U, RETRY = 1U, SUCCEEDED = 2U, FAILED = 3U };
typedef struct { uint32_t id; uint32_t attempt; uint32_t kind; uint32_t value; } Reply;
typedef struct { uint32_t id; uint32_t next_attempt; uint32_t budget; uint32_t value; bool terminal; bool succeeded; } RetryState;
static uint32_t apply_reply(RetryState* state,const Reply* reply) {
    if(state==NULL || reply==NULL || state->terminal) { return IGNORE; }
    if(reply->id!=state->id || reply->attempt!=state->next_attempt) { return IGNORE; }
    if(reply->kind==WORKER_REPLY_SUCCESS) { state->value=reply->value; state->terminal=true; state->succeeded=true; return SUCCEEDED; }
    if(reply->kind==TRANSIENT) {
        if(state->next_attempt<state->budget) { state->next_attempt++; return RETRY; }
        state->terminal=true; return FAILED;
    }
    if(reply->kind==PERMANENT) { state->terminal=true; return FAILED; }
    return IGNORE;
}

int main(void) { RetryState s={.id=40U,.next_attempt=0U,.budget=1U,.value=99U}; Reply stale={.id=40U,.attempt=1U,.kind=WORKER_REPLY_SUCCESS,.value=58U}; if(apply_reply(&s,&stale)!=IGNORE||s.terminal||s.value!=99U)return 1; Reply temp={.id=40U,.attempt=0U,.kind=TRANSIENT}; if(apply_reply(&s,&temp)!=RETRY)return 2; Reply ok={.id=40U,.attempt=1U,.kind=WORKER_REPLY_SUCCESS,.value=58U}; if(apply_reply(&s,&ok)!=SUCCEEDED||s.value!=58U)return 3; RetryState p={.id=41U,.budget=2U}; Reply denied={.id=41U,.kind=PERMANENT}; if(apply_reply(&p,&denied)!=FAILED||p.next_attempt!=0U)return 4; return 0; }
