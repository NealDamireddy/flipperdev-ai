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
#define DOC_CAP 24U
#define CLIP_CAP 12U
typedef struct { char text[DOC_CAP+1U]; uint8_t length; uint8_t anchor; uint8_t cursor; char clip[CLIP_CAP+1U]; uint8_t clip_length; uint8_t rejected; } TextApp;
static bool paste_clip(TextApp* a){uint8_t lo=a->anchor<a->cursor?a->anchor:a->cursor,hi=a->anchor<a->cursor?a->cursor:a->anchor;uint8_t removed=(uint8_t)(hi-lo);uint8_t newlen=(uint8_t)(a->length-removed+a->clip_length);if(newlen>DOC_CAP){a->rejected=1U;return false;}memmove(&a->text[lo+a->clip_length],&a->text[hi],(size_t)(a->length-hi)+1U);memcpy(&a->text[lo],a->clip,a->clip_length);a->length=newlen;a->cursor=(uint8_t)(lo+a->clip_length);a->anchor=a->cursor;a->rejected=0U;return true;}
static void process_ascii(TextApp* a,const AsciiEvent* e){if(e->value==0x08U&&a->cursor>0U){memmove(&a->text[a->cursor-1U],&a->text[a->cursor],(size_t)(a->length-a->cursor)+1U);a->cursor--;a->length--;a->anchor=a->cursor;}else if(e->value==0x0DU){uint8_t lo=a->anchor<a->cursor?a->anchor:a->cursor,hi=a->anchor<a->cursor?a->cursor:a->anchor;a->clip_length=(uint8_t)(hi-lo);if(a->clip_length>CLIP_CAP)a->clip_length=CLIP_CAP;memcpy(a->clip,&a->text[lo],a->clip_length);a->clip[a->clip_length]='\0';}else if(e->value==0x09U){(void)paste_clip(a);}else if(e->value>=32U&&e->value<=126U){if(a->length<DOC_CAP){memmove(&a->text[a->cursor+1U],&a->text[a->cursor],(size_t)(a->length-a->cursor)+1U);a->text[a->cursor]=(char)e->value;a->length++;a->cursor++;a->anchor=a->cursor;}else a->rejected=1U;}}
static void process_input(TextApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyLeft&&a->cursor>0U)a->cursor--;else if(e->key==InputKeyRight&&a->cursor<a->length)a->cursor++;else if(e->key==InputKeyOk){a->anchor=a->cursor;}}

static void input(TextApp* a,InputKey k){InputEvent e={.key=k,.type=InputTypeShort};process_input(a,&e);}
static void ascii(TextApp* a,uint8_t value){AsciiEvent e={.value=value};process_ascii(a,&e);}
int main(void) {
 TextApp a={.text="ABCDEFGHIJKLMNO",.length=15U,.anchor=2U,.cursor=6U};
 ascii(&a,0x0DU); assert(a.clip_length==4U && memcmp(a.clip,"CDEF",4U)==0);
 for(unsigned i=0U;i<6U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<4U;i++)input(&a,InputKeyRight); ascii(&a,0x09U);
 assert(strcmp(a.text,"CDEFEFGHIJKLMNO")==0 && a.length==15U && a.cursor==4U);
 for(unsigned i=0U;i<4U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<12U;i++)input(&a,InputKeyRight); ascii(&a,0x0DU); assert(a.clip_length==12U);
 for(unsigned i=0U;i<3U;i++)input(&a,InputKeyRight);
 for(unsigned i=0U;i<9U;i++)ascii(&a,(uint8_t)'X'); assert(a.length==24U && a.cursor==24U);
 for(unsigned i=0U;i<24U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<2U;i++)input(&a,InputKeyRight);
 char before[DOC_CAP+1U]; memcpy(before,a.text,sizeof(before)); uint8_t len=a.length,cursor=a.cursor,anchor=a.anchor;
 ascii(&a,0x09U); assert(a.rejected==1U && a.length==len && a.cursor==cursor && a.anchor==anchor && memcmp(a.text,before,sizeof(before))==0);
 return 0;
}
