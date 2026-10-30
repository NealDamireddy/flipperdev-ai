#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <stdint.h>
#include <string.h>

enum { EV_BACK = 1U, EV_DONE = 2U, EV_EDIT = 4U };
static void signal_thread(FuriThreadId id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(id, event);
    furi_check((result & FuriFlagError) == 0U);
}
static void on_back(void* context) {
    signal_thread(*(FuriThreadId*)context, EV_BACK);
}
static uint32_t show_until(View* view, FuriThreadId* id) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, on_back, id);
    uint32_t flags = furi_thread_flags_wait(EV_BACK | EV_DONE | EV_EDIT, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (EV_BACK | EV_DONE | EV_EDIT)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}
#include <gui/modules/byte_input.h>
#include <gui/modules/submenu.h>
typedef struct{FuriThreadId thread;uint8_t draft[4];bool saved,apply;}State;
static void save_cb(void*c){State*s=c;s->saved=true;signal_thread(s->thread,EV_DONE);}static void apply_cb(void*c,uint32_t i){State*s=c;s->apply=i==1;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_byteinput_02_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id(),.draft={0,12,0,1}};ByteInput*b=byte_input_alloc();byte_input_set_header_text(b,"Offset hi/lo, mode, flags");byte_input_set_result_callback(b,save_cb,NULL,&s,s.draft,4);uint32_t e=show_until(byte_input_get_view(b),&s.thread);byte_input_free(b);if(e&EV_BACK)return 0;if(!s.saved)return 0;uint16_t bits=((uint16_t)s.draft[0]<<8)|s.draft[1];int32_t offset=(bits&0x8000U)?(int32_t)bits-65536:(int32_t)bits;furi_check(offset>=-2048&&offset<=2048);furi_check(s.draft[2]<3);Submenu*m=submenu_alloc();submenu_set_header(m,"Apply calibration?");submenu_add_item(m,"Apply",1,apply_cb,&s);submenu_add_item(m,"Discard",2,apply_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK)&&s.apply)furi_check(s.draft[3]<=0x0F);return 0;}
