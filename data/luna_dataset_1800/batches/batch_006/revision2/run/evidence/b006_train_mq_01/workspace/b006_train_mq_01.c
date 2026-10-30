#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b006_train_mq_01_app(void* context) {
    UNUSED(context);
typedef struct {uint32_t seq; int16_t value;} Rec; FuriMessageQueue* q=furi_message_queue_alloc(3U,sizeof(Rec));
    Rec in[3]={{.seq=4U,.value=10},{.seq=5U,.value=-2},{.seq=6U,.value=7}}, out={0};
    for(size_t i=0;i<3U;i++)furi_check(furi_message_queue_put(q,&in[i],0U)==FuriStatusOk);
    uint32_t want=4U; int sum=0; for(size_t i=0;i<3U;i++){furi_check(furi_message_queue_get(q,&out,0U)==FuriStatusOk);furi_check(out.seq==want++);sum+=out.value;}
    furi_check(sum==15 && furi_message_queue_get_count(q)==0U); furi_message_queue_free(q);
    return 0;
}
