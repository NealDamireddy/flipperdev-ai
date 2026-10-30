#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; uint8_t start,span,draw_start,draw_span; } AppState;
static const int8_t samples[32]={0,2,5,3,-1,-4,-2,1,6,7,3,0,-3,-6,-2,2,4,1,-1,-5,-7,-3,1,5,6,2,-2,-4,0,3,7,4};
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        app->draw_start=app->start; app->draw_span=app->span; furi_mutex_release(app->mutex);
    }
    uint8_t start=app->draw_start,span=app->draw_span;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<16U||height<28U)return;
    canvas_clear(canvas); char label[24]; snprintf(label,sizeof(label),"Trace %u..%u",(unsigned)start,(unsigned)(start+span-1U)); canvas_draw_str(canvas,2,8,label);
    int32_t x0=4,y0=14; size_t plot_w=width-8U,plot_h=height-20U; if(plot_w<2U||plot_h<2U)return;
    for(uint8_t i=1U;i<span;i++) {
        int32_t x1=x0+(int32_t)((size_t)(i-1U)*(plot_w-1U)/(span-1U));
        int32_t x2=x0+(int32_t)((size_t)i*(plot_w-1U)/(span-1U));
        int32_t y1=y0+(int32_t)((8-samples[start+i-1U])*(int32_t)(plot_h-1U)/16);
        int32_t y2=y0+(int32_t)((8-samples[start+i])*(int32_t)(plot_h-1U)/16);
        canvas_draw_line(canvas,x1,y1,x2,y2);
    }
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind!=UiMessageInput||m->event.input.type!=InputTypeShort)return;
    InputKey key=m->event.input.key; uint8_t old_span=app->span; uint8_t center=(uint8_t)(app->start+app->span/2U);
    if(key==InputKeyUp&&app->span>4U) app->span/=2U;
    else if(key==InputKeyDown&&app->span<32U) app->span*=2U;
    else if(key==InputKeyLeft) { uint8_t step=app->span/4U; if(step==0U)step=1U; if(app->start>step) app->start=(uint8_t)(app->start-step); else app->start=0U; }
    else if(key==InputKeyRight) { uint8_t step=app->span/4U; if(step==0U)step=1U; uint8_t max_start=(uint8_t)(32U-app->span); app->start=app->start+step>max_start?max_start:(uint8_t)(app->start+step); }
    if(app->span!=old_span) { app->start=center>app->span/2U?(uint8_t)(center-app->span/2U):0U; uint8_t max_start=(uint8_t)(32U-app->span); if(app->start>max_start)app->start=max_start; }
}

static void viewport_input(InputEvent* event, void* context) {
    AppState* app=context; UiMessage message={.kind=UiMessageInput}; message.event.input=*event;
    (void)furi_message_queue_put(app->queue,&message,0U);
}
static bool viewport_ascii(AsciiEvent* event, void* context) {
    AppState* app=context; UiMessage message={.kind=UiMessageAscii}; message.event.ascii=*event;
    (void)furi_message_queue_put(app->queue,&message,0U); return true;
}
static void configure_viewport(ViewPort* viewport, AppState* app, ViewPortDrawCallback draw, bool ascii, ViewPortOrientation orientation) {
    view_port_set_orientation(viewport, orientation);
    view_port_draw_callback_set(viewport,draw,app);
    view_port_input_callback_set(viewport,viewport_input,app);
    if(ascii) view_port_ascii_callback_set(viewport,viewport_ascii,app);
}
static void run_ui(AppState* app, ViewPort* viewport, bool ascii, ViewPortOrientation orientation) {
    app->queue=furi_message_queue_alloc(32U,sizeof(UiMessage));
    app->mutex=furi_mutex_alloc(FuriMutexTypeNormal);
    configure_viewport(viewport,app,draw_view,ascii,orientation);
    Gui* gui=furi_record_open(RECORD_GUI);
    gui_add_view_port(gui,viewport,GuiLayerFullscreen);
    bool running=true;
    while(running) {
        UiMessage message;
        if(furi_message_queue_get(app->queue,&message,FuriWaitForever)!=FuriStatusOk) break;
        furi_check(furi_mutex_acquire(app->mutex,FuriWaitForever)==FuriStatusOk);
        bool redraw=true;
        if(message.kind==UiMessageInput && message.event.input.key==InputKeyBack && message.event.input.type==InputTypeLong) {
            running=false;
        } else {
            process_message(app,&message);
        }
        furi_check(furi_mutex_release(app->mutex)==FuriStatusOk);
        if(redraw && running) view_port_update(viewport);
    }
    gui_remove_view_port(gui,viewport);
    view_port_free(viewport);
    furi_record_close(RECORD_GUI);
    furi_mutex_free(app->mutex);
    furi_message_queue_free(app->queue);
}
int32_t b036_train_canvas_trace_inspector_app(void* p) {
    UNUSED(p); AppState app={.start=0U,.span=16U,.draw_start=0U,.draw_span=16U}; ViewPort* viewport=view_port_alloc(); run_ui(&app,viewport,false,ViewPortOrientationHorizontal); return 0;
}
