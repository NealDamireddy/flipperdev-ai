#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define GRAPH_NODES 6U
typedef struct { uint8_t edges[GRAPH_NODES]; uint8_t from; uint8_t to; uint8_t rejected; } GraphApp;
static bool reachable(const GraphApp* a,uint8_t start,uint8_t target){uint8_t seen=0U,stack[GRAPH_NODES],top=0U;stack[top++]=start;while(top>0U){uint8_t n=stack[--top];if(n==target)return true;if((seen&(1U<<n))!=0U)continue;seen|=(uint8_t)(1U<<n);for(uint8_t j=0U;j<GRAPH_NODES;j++)if((a->edges[n]&(1U<<j))!=0U&&(seen&(1U<<j))==0U&&top<GRAPH_NODES)stack[top++]=j;}return false;}
static bool add_edge(GraphApp* a,uint8_t from,uint8_t to){if(from>=GRAPH_NODES||to>=GRAPH_NODES||from==to)return false;if((a->edges[from]&(1U<<to))!=0U)return true;if(reachable(a,to,from))return false;a->edges[from]|=(uint8_t)(1U<<to);return true;}
static void process_input(GraphApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp&&a->from>0U)a->from--;else if(e->key==InputKeyDown&&a->from+1U<GRAPH_NODES)a->from++;else if(e->key==InputKeyLeft&&a->to>0U)a->to--;else if(e->key==InputKeyRight&&a->to+1U<GRAPH_NODES)a->to++;else if(e->key==InputKeyOk){a->rejected=(uint8_t)!add_edge(a,a->from,a->to);}}

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; GraphApp model; } App;
typedef struct { InputEvent event; } Message;
static void viewport_input(InputEvent* event, void* context) {
    App* app=context; Message m={.event=*event}; (void)furi_message_queue_put(app->queue,&m,0U);
}
static void draw_view(Canvas* canvas, void* context) {
    App* app=context; GraphApp snapshot;
    if(furi_mutex_acquire(app->mutex,0U)!=FuriStatusOk) return;
    snapshot=app->model;
    if(furi_mutex_release(app->mutex)!=FuriStatusOk) return;
    canvas_clear(canvas);canvas_set_font(canvas,FontPrimary);canvas_draw_str(canvas,2,9,"Acyclic graph");canvas_set_font(canvas,FontSecondary);for(uint8_t i=0U;i<GRAPH_NODES;i++){int16_t y=(int16_t)(18+(int16_t)i*7);char line[28];snprintf(line,sizeof(line),"%c Node %u -> %02X",i==snapshot.from?'>':' ',(unsigned)i,(unsigned)snapshot.edges[i]);canvas_draw_str(canvas,2,y,line);}canvas_draw_str(canvas,2,63,snapshot.rejected?"Cycle rejected":"Up/down from, L/R to, OK add");
}
int32_t b094_train_canvas_finite_graph_cycle_guard_app(void* p) {
    UNUSED(p); App app={.model={.edges={0x02U,0x04U,0x00U,0x00U,0x00U,0x00U},.from=2U,.to=0U}};
    app.queue=furi_message_queue_alloc(16U,sizeof(Message));
    app.mutex=furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport=view_port_alloc(); view_port_set_orientation(viewport,ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport,draw_view,&app); view_port_input_callback_set(viewport,viewport_input,&app);
    Gui* gui=furi_record_open(RECORD_GUI); gui_add_view_port(gui,viewport,GuiLayerFullscreen);
    bool running=true;
    while(running) { Message m; if(furi_message_queue_get(app.queue,&m,FuriWaitForever)!=FuriStatusOk) break;
        furi_check(furi_mutex_acquire(app.mutex,FuriWaitForever)==FuriStatusOk);
        if(m.event.key==InputKeyBack&&m.event.type==InputTypeLong) running=false;
        else process_input(&app->model,&m.event);
        furi_check(furi_mutex_release(app.mutex)==FuriStatusOk); if(running) view_port_update(viewport);
    }
    gui_remove_view_port(gui,viewport); view_port_free(viewport); furi_record_close(RECORD_GUI);
    furi_mutex_free(app.mutex); furi_message_queue_free(app.queue); return 0;
}
