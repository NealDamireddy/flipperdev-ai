#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define TREE_NODES 8U
#define NO_NODE 0xFFU
typedef struct { uint16_t expanded; uint8_t selected; } TreeApp;
static const uint8_t parent_node[TREE_NODES]={0U,0U,0U,1U,1U,0U,5U,5U};
static const uint8_t first_child[TREE_NODES]={1U,3U,NO_NODE,NO_NODE,NO_NODE,6U,NO_NODE,NO_NODE};
static const uint8_t next_sibling[TREE_NODES]={NO_NODE,2U,5U,4U,NO_NODE,NO_NODE,7U,NO_NODE};
static const char* node_names[TREE_NODES]={"Root","Projects","Recent","Drafts","Saved","Tools","Calc","Search"};
static void append_visible(uint8_t node,uint16_t expanded,uint8_t* out,uint8_t* count){out[(*count)++]=node;if((expanded&(uint16_t)(1U<<node))==0U)return;uint8_t child=first_child[node];while(child!=NO_NODE){append_visible(child,expanded,out,count);child=next_sibling[child];}}
static uint8_t visible_nodes(uint16_t expanded,uint8_t* out){uint8_t n=0U;append_visible(0U,expanded,out,&n);return n;}
static void tree_move(TreeApp* a,int8_t direction){uint8_t v[TREE_NODES];uint8_t n=visible_nodes(a->expanded,v),i=0U;while(i<n&&v[i]!=a->selected)i++;if(direction<0&&i>0U)a->selected=v[i-1U];if(direction>0&&i+1U<n)a->selected=v[i+1U];}
static void tree_collapse(TreeApp* a){uint16_t bit=(uint16_t)(1U<<a->selected);if((a->expanded&bit)!=0U){a->expanded&=(uint16_t)~bit;return;}if(a->selected!=0U){uint8_t p=parent_node[a->selected];a->expanded&=(uint16_t)~(1U<<p);a->selected=p;}}
static void process_input(TreeApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp)tree_move(a,-1);else if(e->key==InputKeyDown)tree_move(a,1);else if(e->key==InputKeyRight&&first_child[a->selected]!=NO_NODE)a->expanded|=(uint16_t)(1U<<a->selected);else if(e->key==InputKeyLeft||e->key==InputKeyBack)tree_collapse(a);}

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; TreeApp model; } App;
typedef struct { InputEvent event; } Message;
static void viewport_input(InputEvent* event, void* context) {
    App* app=context; Message m={.event=*event}; (void)furi_message_queue_put(app->queue,&m,0U);
}
static void draw_view(Canvas* canvas, void* context) {
    App* app=context; TreeApp snapshot;
    if(furi_mutex_acquire(app->mutex,0U)!=FuriStatusOk) return;
    snapshot=app->model;
    if(furi_mutex_release(app->mutex)!=FuriStatusOk) return;
    uint8_t visible[TREE_NODES]; uint8_t count=visible_nodes(snapshot.expanded,visible); canvas_clear(canvas); canvas_set_font(canvas,FontPrimary); canvas_draw_str(canvas,2,9,"Tree browser"); canvas_set_font(canvas,FontSecondary); for(uint8_t i=0U;i<count&&i<6U;i++){uint8_t n=visible[i],depth=0U,w=n;while(w!=0U&&depth<TREE_NODES){depth++;w=parent_node[w];}int16_t y=(int16_t)(20+(int16_t)i*7);int16_t x=(int16_t)(2+(int16_t)depth*7);if(n==snapshot.selected)canvas_draw_frame(canvas,1,y-6,126,7);canvas_draw_str(canvas,x,y,node_names[n]);} canvas_draw_str(canvas,2,63,"Right opens; Left collapses");
}
int32_t b092_train_canvas_hierarchical_tree_browser_app(void* p) {
    UNUSED(p); App app={.model={.expanded=1U,.selected=0U}};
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
