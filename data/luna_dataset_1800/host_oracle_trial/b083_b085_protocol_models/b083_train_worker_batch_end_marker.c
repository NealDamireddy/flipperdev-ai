#include <stddef.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
enum { MESSAGE_SAMPLE = 1U, MESSAGE_END = 2U };
typedef struct { uint32_t kind; uint32_t sequence; uint32_t value; } StreamMessage;
static bool consume_sample(
    const StreamMessage* message,
    uint32_t* expected_sequence,
    uint32_t* count,
    uint32_t* total) {
    if(message == NULL || expected_sequence == NULL || count == NULL || total == NULL) {
        return false;
    }
    if(message->kind != MESSAGE_SAMPLE || message->sequence != *expected_sequence) {
        return false;
    }
    *total += message->value;
    (*count)++;
    (*expected_sequence)++;
    return true;
}
int main(void) {
    StreamMessage m[4]={{.kind=MESSAGE_SAMPLE,.sequence=1U,.value=6U},{.kind=MESSAGE_SAMPLE,.sequence=2U,.value=11U},{.kind=MESSAGE_SAMPLE,.sequence=3U,.value=17U},{.kind=MESSAGE_SAMPLE,.sequence=4U,.value=20U}};
    uint32_t seq=1U,count=0U,total=0U;
    for(size_t i=0U;i<4U;i++) if(!consume_sample(&m[i],&seq,&count,&total)) return 1;
    if(count!=4U||total!=54U||seq!=5U) return 2;
    StreamMessage end={.kind=MESSAGE_END,.sequence=4U,.value=0U};
    if(consume_sample(&end,&seq,&count,&total)) return 3;
    return 0;
}
