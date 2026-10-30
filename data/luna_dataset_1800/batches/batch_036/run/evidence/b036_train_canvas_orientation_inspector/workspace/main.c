#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; uint16_t counts[InputKeyMAX],draw_counts[InputKeyMAX]; InputKey last,draw_last; InputType type,draw_type; uint8_t source,draw_source; bool seen,draw_seen; } AppState;
static const char* key_name(InputKey key) {
    switch(key) { case InputKeyUp:return "Up"; case InputKeyDown:return "Down"; case InputKeyLeft:return "Left"; case InputKeyRight:return "Right"; case InputKeyOk:return "OK"; case InputKeyBack:return "Back"; default:return "?"; }
}
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        memcpy(app->draw_counts,app->counts,sizeof(app->draw_counts)); app->draw_last=app->last;
        app->draw_type=app->type; app->draw_source=app->source; app->draw_seen=app->seen;
        furi_mutex_release(app->mutex);
    }
    uint16_t counts[InputKeyMAX]; memcpy(counts,app->draw_counts,sizeof(counts));
    InputKey last=app->draw_last; InputType type=app->draw_type; uint8_t source=app->draw_source; bool seen=app->draw_seen;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<24U||height<40U)return;
    canvas_clear(canvas); canvas_draw_str(canvas,2,8,"Vertical input map");
    char line[32]; snprintf(line,sizeof(line),"Last: %s %u",seen?key_name(last):"none",seen?(unsigned)type:0U); canvas_draw_str(canvas,2,20,line);
    snprintf(line,sizeof(line),"Source: %s",source==INPUT_SEQUENCE_SOURCE_HARDWARE?"hardware":"software"); canvas_draw_str(canvas,2,31,line);
    canvas_draw_str(canvas,2,43,"Up  Down  Left  Right");
    snprintf(line,sizeof(line),"%u    %u     %u     %u",counts[InputKeyUp],counts[InputKeyDown],counts[InputKeyLeft],counts[InputKeyRight]); canvas_draw_str(canvas,2,54,line);
    canvas_draw_str(canvas,2,63,"Vertical orientation");
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind!=UiMessageInput||m->event.input.type!=InputTypeShort)return;
    if(m->event.input.key<InputKeyMAX) { app->last=m->event.input.key; app->type=m->event.input.type; app->source=m->event.input.sequence_source; app->seen=true; if(app->counts[app->last]<UINT16_MAX)app->counts[app->last]++; }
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
int32_t b036_train_canvas_orientation_inspector_app(void* p) {
    UNUSED(p); AppState app={.last=InputKeyMAX,.draw_last=InputKeyMAX,.type=InputTypeShort,.draw_type=InputTypeShort,.source=INPUT_SEQUENCE_SOURCE_HARDWARE,.draw_source=INPUT_SEQUENCE_SOURCE_HARDWARE,.seen=false,.draw_seen=false}; ViewPort* viewport=view_port_alloc(); run_ui(&app,viewport,false,ViewPortOrientationVertical); return 0;
}
