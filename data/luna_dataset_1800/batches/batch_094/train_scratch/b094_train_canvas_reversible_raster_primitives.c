#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define RASTER_SIDE 8U
typedef struct { uint8_t rows[RASTER_SIDE]; uint8_t undo[RASTER_SIDE]; uint8_t undo_valid; uint8_t x0,y0,x1,y1; uint8_t mode; } RasterApp;
static void raster_save(RasterApp* a){memcpy(a->undo,a->rows,sizeof(a->rows));a->undo_valid=1U;}
static void raster_line(RasterApp* a){int16_t x=(int16_t)a->x0,y=(int16_t)a->y0;int16_t dx=(int16_t)(a->x1>=a->x0?a->x1-a->x0:a->x0-a->x1),sx=a->x0<a->x1?1:-1;int16_t dy=-(int16_t)(a->y1>=a->y0?a->y1-a->y0:a->y0-a->y1),sy=a->y0<a->y1?1:-1,err=(int16_t)(dx+dy);for(;;){a->rows[y]|=(uint8_t)(1U<<x);if(x==(int16_t)a->x1&&y==(int16_t)a->y1)break;int16_t e2=(int16_t)(2*err);if(e2>=dy){err=(int16_t)(err+dy);x=(int16_t)(x+sx);}if(e2<=dx){err=(int16_t)(err+dx);y=(int16_t)(y+sy);}}}
static void raster_rect(RasterApp* a){uint8_t xmin=a->x0<a->x1?a->x0:a->x1,xmax=a->x0<a->x1?a->x1:a->x0,ymin=a->y0<a->y1?a->y0:a->y1,ymax=a->y0<a->y1?a->y1:a->y0;for(uint8_t x=xmin;x<=xmax;x++){a->rows[ymin]|=(uint8_t)(1U<<x);a->rows[ymax]|=(uint8_t)(1U<<x);}for(uint8_t y=ymin;y<=ymax;y++){a->rows[y]|=(uint8_t)(1U<<xmin);a->rows[y]|=(uint8_t)(1U<<xmax);}}
static void process_input(RasterApp* a,const InputEvent* e){if(e->type==InputTypeShort&&e->key==InputKeyBack){if(a->undo_valid){memcpy(a->rows,a->undo,sizeof(a->rows));a->undo_valid=0U;}return;}if(e->type==InputTypeShort&&e->key==InputKeyOk){raster_save(a);if(a->mode==0U)raster_line(a);else raster_rect(a);a->mode^=1U;return;}uint8_t* x=e->type==InputTypeLong?&a->x1:&a->x0;uint8_t* y=e->type==InputTypeLong?&a->y1:&a->y0;if(e->type!=InputTypeShort&&e->type!=InputTypeLong)return;if(e->key==InputKeyLeft&&*x>0U)(*x)--;else if(e->key==InputKeyRight&&*x+1U<RASTER_SIDE)(*x)++;else if(e->key==InputKeyUp&&*y>0U)(*y)--;else if(e->key==InputKeyDown&&*y+1U<RASTER_SIDE)(*y)++;}

typedef struct { FuriMessageQueue* queue; FuriMutex* mutex; RasterApp model; } App;
typedef struct { InputEvent event; } Message;
static void viewport_input(InputEvent* event, void* context) {
    App* app=context; Message m={.event=*event}; (void)furi_message_queue_put(app->queue,&m,0U);
}
static void draw_view(Canvas* canvas, void* context) {
    App* app=context; RasterApp snapshot;
    if(furi_mutex_acquire(app->mutex,0U)!=FuriStatusOk) return;
    snapshot=app->model;
    if(furi_mutex_release(app->mutex)!=FuriStatusOk) return;
    canvas_clear(canvas);canvas_set_font(canvas,FontPrimary);canvas_draw_str(canvas,2,9,snapshot.mode==0U?"Line then rectangle":"Rectangle then line");for(uint8_t y=0U;y<RASTER_SIDE;y++)for(uint8_t x=0U;x<RASTER_SIDE;x++)if((snapshot.rows[y]&(1U<<x))!=0U)canvas_draw_box(canvas,20U+x*6U,15U+y*6U,5U,5U);canvas_draw_frame(canvas,19U+snapshot.x0*6U,14U+snapshot.y0*6U,7U,7U);canvas_draw_frame(canvas,19U+snapshot.x1*6U,14U+snapshot.y1*6U,7U,7U);
}
int32_t b094_train_canvas_reversible_raster_primitives_app(void* p) {
    UNUSED(p); App app={.model={.rows={0U,0U,0U,0U,0U,0U,0U,0U},.x0=1U,.y0=1U,.x1=6U,.y1=5U}};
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
