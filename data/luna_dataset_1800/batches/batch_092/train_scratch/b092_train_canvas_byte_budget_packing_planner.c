#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define PACK_ITEMS 6U
#define PACK_BUDGET_MAX 12U
typedef struct { uint8_t budget; uint8_t focus; uint8_t eligible; uint8_t chosen; uint8_t best_mask; uint8_t best_value; uint8_t best_count; } PackApp;
static const uint8_t weights[PACK_ITEMS]={7U,5U,4U,3U,2U,1U};
static const uint8_t values[PACK_ITEMS]={13U,10U,8U,6U,3U,1U};
static void solve_pack(PackApp* a){uint8_t best=0U,bv=0U,bc=0U;for(uint8_t mask=0U;mask<(1U<<PACK_ITEMS);mask++){if((mask&~a->eligible)!=0U)continue;uint8_t w=0U,v=0U,c=0U;for(uint8_t i=0U;i<PACK_ITEMS;i++)if((mask&(1U<<i))!=0U){w=(uint8_t)(w+weights[i]);v=(uint8_t)(v+values[i]);c++;}if(w>a->budget)continue;if(v>bv||(v==bv&&c>bc)||(v==bv&&c==bc&&mask<best)){best=mask;bv=v;bc=c;}}a->best_mask=best;a->best_value=bv;a->best_count=bc;}
static void process_input(PackApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp&&a->focus>0U)a->focus--;else if(e->key==InputKeyDown&&a->focus+1U<PACK_ITEMS)a->focus++;else if(e->key==InputKeyLeft&&a->budget>0U)a->budget--;else if(e->key==InputKeyRight&&a->budget<PACK_BUDGET_MAX)a->budget++;else if(e->key==InputKeyOk)a->eligible^=(uint8_t)(1U<<a->focus);solve_pack(a);}

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; PackApp model; } App;
typedef struct { InputEvent event; } Message;
static void viewport_input(InputEvent* event, void* context) {
    App* app=context; Message m={.event=*event}; (void)furi_message_queue_put(app->queue,&m,0U);
}
static void draw_view(Canvas* canvas, void* context) {
    App* app=context; PackApp snapshot;
    if(furi_mutex_acquire(app->mutex,0U)!=FuriStatusOk) return;
    snapshot=app->model;
    if(furi_mutex_release(app->mutex)!=FuriStatusOk) return;
    canvas_clear(canvas);canvas_set_font(canvas,FontPrimary);char title[24];snprintf(title,sizeof(title),"Budget %u bytes",snapshot.budget);canvas_draw_str(canvas,2,9,title);canvas_set_font(canvas,FontSecondary);for(uint8_t i=0U;i<PACK_ITEMS;i++){int16_t y=(int16_t)(20+(int16_t)i*7);if(i==snapshot.focus)canvas_draw_frame(canvas,0,y-6,126,7);char row[32];snprintf(row,sizeof(row),"%c Item %u %uB +%u",(snapshot.eligible&(1U<<i))?'*':' ',(unsigned)(i+1U),(unsigned)weights[i],(unsigned)values[i]);canvas_draw_str(canvas,2,y,row);}char status[24];snprintf(status,sizeof(status),"Best %u / %u",snapshot.best_value,snapshot.best_count);canvas_draw_str(canvas,2,63,status);
}
int32_t b092_train_canvas_byte_budget_packing_planner_app(void* p) {
    UNUSED(p); App app={.model={.budget=10U,.eligible=0x3FU}};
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
