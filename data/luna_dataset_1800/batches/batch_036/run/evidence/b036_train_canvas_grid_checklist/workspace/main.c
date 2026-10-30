#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; uint8_t selected,draw_selected; uint16_t checked,draw_checked; } AppState;
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        app->draw_selected=app->selected; app->draw_checked=app->checked;
        furi_mutex_release(app->mutex);
    }
    uint8_t selected=app->draw_selected; uint16_t checked=app->draw_checked;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<20U||height<24U)return;
    canvas_clear(canvas); canvas_draw_str(canvas,2,8,"Parts checklist");
    size_t cell_w=width/4U, cell_h=(height-14U)/3U;
    for(uint8_t i=0U;i<12U;i++) {
        size_t x=(i%4U)*cell_w,y=13U+(i/4U)*cell_h;
        if(cell_w>2U&&cell_h>2U) canvas_draw_frame(canvas,x,y,cell_w-1U,cell_h-1U);
        if(i==selected&&cell_w>4U&&cell_h>4U) canvas_draw_frame(canvas,x+2U,y+2U,cell_w-5U,cell_h-5U);
        char label[4]; snprintf(label,sizeof(label),"%02u",(unsigned)(i+1U));
        canvas_draw_str(canvas,x+4U,y+11U,label);
        if(checked&(1U<<i)) canvas_draw_disc(canvas,x+cell_w-5U,y+5U,2U);
    }
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind!=UiMessageInput||m->event.input.type!=InputTypeShort)return;
    InputKey key=m->event.input.key; uint8_t i=app->selected,row=i/4U,col=i%4U;
    if(key==InputKeyUp&&row>0U) app->selected-=4U;
    else if(key==InputKeyDown&&row<2U) app->selected+=4U;
    else if(key==InputKeyLeft&&col>0U) app->selected--;
    else if(key==InputKeyRight&&col<3U) app->selected++;
    else if(key==InputKeyOk) app->checked^=(uint16_t)(1U<<app->selected);
    else if(key==InputKeyBack) app->checked=0U;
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
int32_t b036_train_canvas_grid_checklist_app(void* p) {
    UNUSED(p); AppState app={.selected=0U,.draw_selected=0U,.checked=0U,.draw_checked=0U}; ViewPort* viewport=view_port_alloc();
    run_ui(&app,viewport,false,ViewPortOrientationHorizontal); return 0;
}
