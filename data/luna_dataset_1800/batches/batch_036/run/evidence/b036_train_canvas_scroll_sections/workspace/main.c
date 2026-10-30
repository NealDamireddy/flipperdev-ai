#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; uint8_t selected,draw_selected; uint8_t first,draw_first; uint8_t visible; uint16_t saved,draw_saved; } AppState;
static const char* const items[]={"Battery","Display","Radio","Storage","Buttons","Audio","Clock","Power","About","Diagnostics"};
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        app->draw_selected=app->selected; app->draw_first=app->first; app->draw_saved=app->saved;
        furi_mutex_release(app->mutex);
    }
    uint8_t selected=app->draw_selected,first=app->draw_first; uint16_t saved=app->draw_saved;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<20U||height<20U)return;
    size_t row_h=10U,top=14U,visible=(height-top)/row_h; if(visible==0U)visible=1U; if(visible>10U)visible=10U;
    canvas_clear(canvas); canvas_draw_str(canvas,2,8,"Setup sections");
    for(size_t slot=0U;slot<visible&&first+slot<10U;slot++) {
        uint8_t index=(uint8_t)(first+slot); size_t y=top+slot*row_h;
        if(index==selected) canvas_draw_frame(canvas,0,y-7U,width-4U,row_h);
        canvas_draw_str(canvas,3,y,items[index]);
        if(saved&(1U<<index)) canvas_draw_str(canvas,width-13U,y,"*");
    }
    canvas_draw_line(canvas,width-2U,top,width-2U,height-2U);
    size_t max_first=10U-visible; size_t thumb_h=height>20U? (height-18U)*visible/10U:1U;
    size_t thumb_y=top+(max_first?((height-18U-thumb_h)*first/max_first):0U);
    canvas_draw_box(canvas,width-3U,thumb_y,2U,thumb_h?thumb_h:1U);
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind!=UiMessageInput||m->event.input.type!=InputTypeShort)return;
    InputKey key=m->event.input.key;
    if(key==InputKeyUp&&app->selected>0U) app->selected--;
    else if(key==InputKeyDown&&app->selected<9U) app->selected++;
    else if(key==InputKeyOk) app->saved^=(uint16_t)(1U<<app->selected);
    else return;
    uint8_t visible=app->visible; if(visible==0U)visible=1U;
    if(app->selected<app->first) app->first=app->selected;
    else if(app->selected>=app->first+visible) app->first=(uint8_t)(app->selected-visible+1U);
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
int32_t b036_train_canvas_scroll_sections_app(void* p) {
    UNUSED(p); AppState app={.selected=0U,.draw_selected=0U,.first=0U,.draw_first=0U,.visible=5U,.saved=0U,.draw_saved=0U}; ViewPort* viewport=view_port_alloc();
    view_port_set_height(viewport,64U);
    run_ui(&app,viewport,false,ViewPortOrientationHorizontal); return 0;
}
