#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; uint8_t low,high,saved_low,saved_high,draw_low,draw_high; bool editing_low,dirty,draw_editing_low,draw_dirty; } AppState;
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        app->draw_low=app->low; app->draw_high=app->high;
        app->draw_editing_low=app->editing_low; app->draw_dirty=app->dirty;
        furi_mutex_release(app->mutex);
    }
    uint8_t low=app->draw_low,high=app->draw_high; bool active_low=app->draw_editing_low,dirty=app->draw_dirty;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<20U||height<30U)return;
    canvas_clear(canvas); canvas_draw_str(canvas,2,8,"Alert range");
    size_t left=8U,rail=width>16U?width-16U:1U,y=32U;
    canvas_draw_line(canvas,left,y,left+rail,y);
    size_t lx=left+(size_t)low*rail/100U,hx=left+(size_t)high*rail/100U;
    canvas_draw_disc(canvas,lx,y,active_low?4U:3U); canvas_draw_disc(canvas,hx,y,active_low?3U:4U);
    char text[32]; snprintf(text,sizeof(text),"%u .. %u",(unsigned)low,(unsigned)high); canvas_draw_str(canvas,2,48,text);
    canvas_draw_str(canvas,2,60,dirty?"OK save  Back undo":"OK saved  < > end");
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind!=UiMessageInput||m->event.input.type!=InputTypeShort)return;
    InputKey key=m->event.input.key;
    if(key==InputKeyLeft) app->editing_low=true;
    else if(key==InputKeyRight) app->editing_low=false;
    else if(key==InputKeyBack&&app->dirty) { app->low=app->saved_low; app->high=app->saved_high; app->dirty=false; }
    else if(key==InputKeyOk) { app->saved_low=app->low; app->saved_high=app->high; app->dirty=false; }
    else if(key==InputKeyUp||key==InputKeyDown) {
        int step=key==InputKeyUp?5:-5;
        if(app->editing_low) { int v=(int)app->low+step; if(v<0)v=0; if(v>(int)app->high-5)v=(int)app->high-5; app->low=(uint8_t)v; }
        else { int v=(int)app->high+step; if(v>100)v=100; if(v<(int)app->low+5)v=(int)app->low+5; app->high=(uint8_t)v; }
        app->dirty=true;
    }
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
int32_t b036_train_canvas_range_editor_app(void* p) {
    UNUSED(p); AppState app={.low=20U,.high=80U,.saved_low=20U,.saved_high=80U,.draw_low=20U,.draw_high=80U,.editing_low=true,.dirty=false,.draw_editing_low=true,.draw_dirty=false};
    ViewPort* viewport=view_port_alloc(); run_ui(&app,viewport,false,ViewPortOrientationHorizontal); return 0;
}
