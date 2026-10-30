#include <stddef.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint32_t generation;
    uint32_t key;
    uint32_t value;
    int32_t status;
} QueryReply;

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

int main(void) {
    ReplySelection s={.generation=8U,.key=4U,.value=999U,.found=false};
    QueryReply stale={.generation=7U,.key=4U,.value=41U,.status=0};
    QueryReply wrong={.generation=8U,.key=3U,.value=33U,.status=0};
    QueryReply match={.generation=8U,.key=4U,.value=44U,.status=0};
    if(apply_reply(&s,&stale)||s.found||s.value!=999U) return 1;
    if(apply_reply(&s,&wrong)||s.found||s.value!=999U) return 2;
    if(!apply_reply(&s,&match)||!s.found||s.value!=44U) return 3;
    return 0;
}
