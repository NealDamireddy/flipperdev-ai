#include <furi.h>
#include <furi/core/event_loop.h>
#include <furi/core/message_queue.h>

typedef struct {
    FuriEventLoop* loop;
    uint32_t applied;
    uint32_t checksum;
    bool shutdown_seen;
} Service;

typedef struct {
    uint8_t kind;
    uint16_t value;
} ServiceMessage;

static void service_ready(FuriEventLoopObject* object, void* context) {
    Service* service = context;
    FuriMessageQueue* queue = (FuriMessageQueue*)object;
    ServiceMessage message = {0};
    while(furi_message_queue_get(queue, &message, 0U) == FuriStatusOk) {
        if(message.kind == 0xFFU) {
            service->shutdown_seen = true;
            furi_event_loop_stop(service->loop);
            break;
        }
        furi_check(message.kind == 1U);
        service->applied++;
        service->checksum = (service->checksum << 1U) ^ message.value;
    }
}

int32_t b051_train_loop_shutdown_01_app(void* context) {
    UNUSED(context);
    FuriEventLoop* loop = furi_event_loop_alloc();
    FuriMessageQueue* queue = furi_message_queue_alloc(3U, sizeof(ServiceMessage));
    Service service = {.loop = loop, .applied = 0U, .checksum = 0U, .shutdown_seen = false};
    const ServiceMessage messages[] = {{1U, 9U}, {1U, 6U}, {0xFFU, 0U}};
    for(size_t i = 0U; i < COUNT_OF(messages); ++i) {
        furi_check(furi_message_queue_put(queue, &messages[i], 0U) == FuriStatusOk);
    }
    furi_event_loop_subscribe_message_queue(
        loop, queue, FuriEventLoopEventIn, service_ready, &service);
    furi_event_loop_run(loop);
    furi_event_loop_unsubscribe(loop, (FuriEventLoopObject*)queue);
    furi_check(service.shutdown_seen);
    furi_check(service.applied == 2U);
    furi_check(service.checksum == 20U);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_message_queue_free(queue);
    furi_event_loop_free(loop);
    return 0;
}
