#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>

typedef enum { UiMessageInput, UiMessageAscii } UiMessageKind;
typedef struct { UiMessageKind kind; union { InputEvent input; AsciiEvent ascii; } event; } UiMessage;

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; char draft[7],draw_draft[7]; uint8_t length; uint8_t bytes[3],draw_bytes[3]; bool has_value,error,draw_has_value,draw_error; } AppState;
static int hex_nibble(uint8_t c) {
    if(c>='0'&&c<='9') return c-'0';
    if(c>='A'&&c<='F') return c-'A'+10;
    if(c>='a'&&c<='f') return c-'a'+10;
    return -1;
}
static void commit_draft(AppState* app) {
    if(app->length!=6U) { app->error=true; return; }
    uint8_t staged[3];
    for(size_t i=0U;i<3U;i++) { int hi=hex_nibble((uint8_t)app->draft[i*2U]); int lo=hex_nibble((uint8_t)app->draft[i*2U+1U]); if(hi<0||lo<0) { app->error=true; return; } staged[i]=(uint8_t)((hi<<4)|lo); }
    memcpy(app->bytes,staged,sizeof(staged)); app->has_value=true; app->error=false;
}
static void draw_view(Canvas* canvas,void* context) {
    AppState* app=context;
    if(furi_mutex_acquire(app->mutex,0U)==FuriStatusOk) {
        memcpy(app->draw_draft,app->draft,sizeof(app->draw_draft));
        memcpy(app->draw_bytes,app->bytes,sizeof(app->draw_bytes));
        app->draw_has_value=app->has_value; app->draw_error=app->error;
        furi_mutex_release(app->mutex);
    }
    char draft[7]; memcpy(draft,app->draw_draft,sizeof(draft)); uint8_t bytes[3]; memcpy(bytes,app->draw_bytes,sizeof(bytes)); bool has=app->draw_has_value,error=app->draw_error;
    size_t width=canvas_width(canvas),height=canvas_height(canvas); if(width<24U||height<30U)return;
    canvas_clear(canvas); canvas_draw_str(canvas,2,9,"RGB hex editor"); canvas_draw_frame(canvas,2U,16U,width-4U,14U); canvas_draw_str(canvas,5,26,draft);
    char value[24]; if(has) snprintf(value,sizeof(value),"%02X  %02X  %02X",(unsigned)bytes[0],(unsigned)bytes[1],(unsigned)bytes[2]); else snprintf(value,sizeof(value),"No committed value");
    canvas_draw_str(canvas,3,43,value); canvas_draw_str(canvas,3,58,error?"Invalid: old value kept":"Type 6 hex, Enter saves");
}
static void process_message(AppState* app,const UiMessage* m) {
    if(m->kind==UiMessageInput) {
        if(m->event.input.type==InputTypeShort&&m->event.input.key==InputKeyBack) { app->length=0U; app->draft[0]='\\0'; app->error=false; }
        return;
    }
    uint8_t c=m->event.ascii.value;
    if(c==AsciiValueBS) { if(app->length>0U) app->draft[--app->length]='\\0'; app->error=false; }
    else if(c==AsciiValueCR) commit_draft(app);
    else if(c>=0x20U&&c<=0x7EU) { if(app->length<6U) { app->draft[app->length++]=(char)c; app->draft[app->length]='\\0'; app->error=false; } else app->error=true; }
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
int32_t b036_train_canvas_hex_entry_app(void* p) {
    UNUSED(p); AppState app={.draft="",.draw_draft="",.length=0U,.bytes={0U,0U,0U},.draw_bytes={0U,0U,0U},.has_value=false,.error=false,.draw_has_value=false,.draw_error=false}; ViewPort* viewport=view_port_alloc();
    run_ui(&app,viewport,true,ViewPortOrientationHorizontal); return 0;
}
