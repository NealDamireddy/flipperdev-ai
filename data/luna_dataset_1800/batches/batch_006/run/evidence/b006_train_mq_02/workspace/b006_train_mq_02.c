#include <furi.h>
#include <furi/core/message_queue.h>

int32_t b006_train_mq_02_app(void* context) {
    UNUSED(context);
typedef struct {uint8_t type; uint16_t value;} Item; FuriMessageQueue* q=furi_message_queue_alloc(2U,sizeof(Item));
    Item a={.type=1U,.value=2U},b={.type=1U,.value=4U},c={.type=1U,.value=8U};
    furi_check(furi_message_queue_put(q,&a,0U)==FuriStatusOk && furi_message_queue_put(q,&b,0U)==FuriStatusOk);
    FuriStatus third=furi_message_queue_put(q,&c,0U); if(third!=FuriStatusOk)furi_check(furi_message_queue_reset(q)==FuriStatusOk);
    furi_check(third==FuriStatusErrorResource && furi_message_queue_get_count(q)==0U && furi_message_queue_get_space(q)==2U); furi_message_queue_free(q);
    return 0;
}
