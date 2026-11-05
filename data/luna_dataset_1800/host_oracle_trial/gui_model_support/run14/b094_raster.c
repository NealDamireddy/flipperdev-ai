#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct FuriMessageQueue FuriMessageQueue;
typedef struct FuriMutex FuriMutex;
typedef enum {
    InputKeyUp,
    InputKeyDown,
    InputKeyRight,
    InputKeyLeft,
    InputKeyOk,
    InputKeyBack,
    InputKeyMAX, /**< Special value */
} InputKey;
typedef enum {
    InputTypePress, /**< Press event, emitted after debounce */
    InputTypeRelease, /**< Release event, emitted after debounce */
    InputTypeShort, /**< Short event, emitted after InputTypeRelease done within INPUT_LONG_PRESS interval */
    InputTypeLong, /**< Long event, emitted after INPUT_LONG_PRESS_COUNTS interval, asynchronous to InputTypeRelease  */
    InputTypeRepeat, /**< Repeat event, emitted with INPUT_LONG_PRESS_COUNTS period after InputTypeLong event */
    InputTypeMAX, /**< Special value for exceptional */
} InputType;
typedef struct {
    union {
        uint32_t sequence;
        struct {
            uint8_t sequence_source   : 2;
            uint32_t sequence_counter : 30;
        };
    };
    InputKey key;
    InputType type;
} InputEvent;
typedef struct {
    uint8_t value;
} AsciiEvent;
#define RASTER_SIDE 8U
typedef struct { uint8_t rows[RASTER_SIDE]; uint8_t undo[RASTER_SIDE]; uint8_t undo_valid; uint8_t x0,y0,x1,y1; uint8_t mode; } RasterApp;
static void raster_save(RasterApp* a){memcpy(a->undo,a->rows,sizeof(a->rows));a->undo_valid=1U;}
static void raster_line(RasterApp* a){int16_t x=(int16_t)a->x0,y=(int16_t)a->y0;int16_t dx=(int16_t)(a->x1>=a->x0?a->x1-a->x0:a->x0-a->x1),sx=a->x0<a->x1?1:-1;int16_t dy=-(int16_t)(a->y1>=a->y0?a->y1-a->y0:a->y0-a->y1),sy=a->y0<a->y1?1:-1,err=(int16_t)(dx+dy);for(;;){a->rows[y]|=(uint8_t)(1U<<x);if(x==(int16_t)a->x1&&y==(int16_t)a->y1)break;int16_t e2=(int16_t)(2*err);if(e2>=dy){err=(int16_t)(err+dy);x=(int16_t)(x+sx);}if(e2<=dx){err=(int16_t)(err+dx);y=(int16_t)(y+sy);}}}
static void raster_rect(RasterApp* a){uint8_t xmin=a->x0<a->x1?a->x0:a->x1,xmax=a->x0<a->x1?a->x1:a->x0,ymin=a->y0<a->y1?a->y0:a->y1,ymax=a->y0<a->y1?a->y1:a->y0;for(uint8_t x=xmin;x<=xmax;x++){a->rows[ymin]|=(uint8_t)(1U<<x);a->rows[ymax]|=(uint8_t)(1U<<x);}for(uint8_t y=ymin;y<=ymax;y++){a->rows[y]|=(uint8_t)(1U<<xmin);a->rows[y]|=(uint8_t)(1U<<xmax);}}
static void process_input(RasterApp* a,const InputEvent* e){if(e->type==InputTypeShort&&e->key==InputKeyBack){if(a->undo_valid){memcpy(a->rows,a->undo,sizeof(a->rows));a->undo_valid=0U;}return;}if(e->type==InputTypeShort&&e->key==InputKeyOk){raster_save(a);if(a->mode==0U)raster_line(a);else raster_rect(a);a->mode^=1U;return;}uint8_t* x=e->type==InputTypeLong?&a->x1:&a->x0;uint8_t* y=e->type==InputTypeLong?&a->y1:&a->y0;if(e->type!=InputTypeShort&&e->type!=InputTypeLong)return;if(e->key==InputKeyLeft&&*x>0U)(*x)--;else if(e->key==InputKeyRight&&*x+1U<RASTER_SIDE)(*x)++;else if(e->key==InputKeyUp&&*y>0U)(*y)--;else if(e->key==InputKeyDown&&*y+1U<RASTER_SIDE)(*y)++;}

int main(void) {
 RasterApp a={.x0=1U,.y0=1U,.x1=6U,.y1=5U};
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok);
 const uint8_t line[RASTER_SIDE]={0U,0x02U,0x04U,0x18U,0x20U,0x40U,0U,0U};
 assert(memcmp(a.rows,line,sizeof(line))==0);
 InputEvent back={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&back);
 const uint8_t empty[RASTER_SIDE]={0}; assert(memcmp(a.rows,empty,sizeof(empty))==0 && !a.undo_valid);
 a.x0=6U;a.y0=5U;a.x1=1U;a.y1=1U;
 process_input(&a,&ok); assert(a.rows[1]==0x7EU && a.rows[5]==0x7EU); for(uint8_t y=2U;y<=4U;y++)assert(a.rows[y]==0x42U);
 assert(a.undo_valid && a.mode==0U); process_input(&a,&back); assert(memcmp(a.rows,empty,sizeof(empty))==0);
 a.x0=3U;a.y0=3U;a.x1=3U;a.y1=3U; process_input(&a,&ok); assert(a.rows[3]==0x08U);
 return 0;
}
