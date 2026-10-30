#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define ITEM_COUNT 8U
typedef struct { uint8_t selected_mask; uint8_t anchor_id; uint8_t cursor_id; uint8_t filter; } FilterApp;
static const uint8_t item_ids[ITEM_COUNT]={11U,12U,13U,14U,15U,16U,17U,18U};
static const uint8_t item_group[ITEM_COUNT]={0U,0U,1U,1U,0U,1U,0U,1U};
static bool item_visible(uint8_t index,uint8_t filter){return filter==0U||item_group[index]==(uint8_t)(filter-1U);}
static int8_t item_index(uint8_t id){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_ids[i]==id)return (int8_t)i;return -1;}
static uint8_t first_visible(uint8_t filter){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,filter))return item_ids[i];return 0U;}
static uint8_t visible_next(uint8_t id,uint8_t filter,int8_t dir){int8_t i=item_index(id);if(i<0)return first_visible(filter);for(int8_t j=(int8_t)(i+dir);j>=0&&j<ITEM_COUNT;j=(int8_t)(j+dir))if(item_visible((uint8_t)j,filter))return item_ids[j];return id;}
static void change_filter(FilterApp* a,uint8_t f){a->filter=f;int8_t anchor=item_index(a->anchor_id);if(anchor>=0&&item_visible((uint8_t)anchor,f))a->cursor_id=a->anchor_id;else a->cursor_id=first_visible(f);}
static void toggle_visible(FilterApp* a){bool all=true;for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter)&&(a->selected_mask&(1U<<i))==0U)all=false;for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter)){if(all)a->selected_mask&=(uint8_t)~(1U<<i);else a->selected_mask|=(uint8_t)(1U<<i);}}
static void process_input(FilterApp* a,const InputEvent* e){if(e->key==InputKeyOk&&e->type==InputTypeLong){toggle_visible(a);return;}if(e->type!=InputTypeShort)return;if(e->key==InputKeyLeft)a->filter=(uint8_t)((a->filter+2U)%3U),change_filter(a,a->filter);else if(e->key==InputKeyRight)change_filter(a,(uint8_t)((a->filter+1U)%3U));else if(e->key==InputKeyUp)a->cursor_id=visible_next(a->cursor_id,a->filter,-1);else if(e->key==InputKeyDown)a->cursor_id=visible_next(a->cursor_id,a->filter,1);else if(e->key==InputKeyOk){if(e->type==InputTypeShort){int8_t i=item_index(a->cursor_id);if(i>=0)a->selected_mask^=(uint8_t)(1U<<i);a->anchor_id=a->cursor_id;}else toggle_visible(a);}else if(e->key==InputKeyBack){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter))a->selected_mask&=(uint8_t)~(1U<<i);}}

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; FilterApp model; } App;
typedef struct { InputEvent event; } Message;
static void viewport_input(InputEvent* event, void* context) {
    App* app=context; Message m={.event=*event}; (void)furi_message_queue_put(app->queue,&m,0U);
}
static void draw_view(Canvas* canvas, void* context) {
    App* app=context; FilterApp snapshot;
    if(furi_mutex_acquire(app->mutex,0U)!=FuriStatusOk) return;
    snapshot=app->model;
    if(furi_mutex_release(app->mutex)!=FuriStatusOk) return;
    static const char* names[ITEM_COUNT]={"A-11","A-12","B-13","B-14","A-15","B-16","A-17","B-18"}; canvas_clear(canvas);canvas_set_font(canvas,FontPrimary);canvas_draw_str(canvas,2,9,snapshot.filter==0U?"All items":snapshot.filter==1U?"Group A":"Group B");canvas_set_font(canvas,FontSecondary);uint8_t row=0U;for(uint8_t i=0U;i<ITEM_COUNT&&row<6U;i++)if(item_visible(i,snapshot.filter)){int16_t y=(int16_t)(21+(int16_t)row*7);if(item_ids[i]==snapshot.cursor_id)canvas_draw_frame(canvas,1,y-6,126,7);canvas_draw_str(canvas,4,y,(snapshot.selected_mask&(1U<<i))?"[x]":"[ ]");canvas_draw_str(canvas,28,y,names[i]);row++;}canvas_draw_str(canvas,2,63,"OK toggles; long OK visible set");
}
int32_t b092_train_canvas_filtered_stable_multiselect_app(void* p) {
    UNUSED(p); App app={.model={.anchor_id=11U,.cursor_id=11U,.filter=0U}};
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
