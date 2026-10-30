#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b006_train_mq_03_app(void* context) {
    UNUSED(context);
typedef struct {uint8_t channel; int16_t sample;} Sample; FuriMessageQueue* q=furi_message_queue_alloc(4U,sizeof(Sample));
    Sample a[4]={{.channel=1U,.sample=4},{.channel=2U,.sample=10},{.channel=1U,.sample=7},{.channel=2U,.sample=-2}}, x={0};
    for(size_t i=0;i<4U;i++)furi_check(furi_message_queue_put(q,&a[i],0U)==FuriStatusOk);
    int totals[3]={0}; while(furi_message_queue_get_count(q)){furi_check(furi_message_queue_get(q,&x,0U)==FuriStatusOk);furi_check(x.channel>=1U && x.channel<=2U);totals[x.channel]+=x.sample;}
    furi_check(totals[1]==11 && totals[2]==8 && furi_message_queue_get_count(q)==0U); furi_message_queue_free(q);
    return 0;
}
