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
#include <gui/modules/submenu.h>
typedef struct { FuriThreadId thread; uint32_t profile, source, transform; } State;
static void profile_cb(void* c,uint32_t id){State*s=c;s->profile=id;signal_thread(s->thread,EV_DONE);}
static void source_cb(void* c,uint32_t id){State*s=c;s->source=id;signal_thread(s->thread,EV_DONE);}
static void transform_cb(void* c,uint32_t id){State*s=c;s->transform=id;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_submenu_01_app(void* context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};
 Submenu*m=submenu_alloc();submenu_set_header(m,"Choose profile");submenu_add_item(m,"Field log",11,profile_cb,&s);submenu_add_item(m,"Lab capture",12,profile_cb,&s);
 uint32_t e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;furi_check(s.profile==11||s.profile==12);
 m=submenu_alloc();submenu_set_header(m,s.profile==11?"Field source":"Lab source");
 submenu_add_item(m,"Local cache",s.profile==11?21:31,source_cb,&s);submenu_add_item(m,s.profile==11?"Radio dump":"USB capture",s.profile==11?22:32,source_cb,&s);
 e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;
 furi_check((s.profile==11&&(s.source==21||s.source==22))||(s.profile==12&&(s.source==31||s.source==32)));
 m=submenu_alloc();submenu_set_header(m,"Transform");submenu_add_item(m,"Keep raw",41,transform_cb,&s);submenu_add_item(m,"Normalize fields",42,transform_cb,&s);
 e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;furi_check(s.transform==41||s.transform==42);return 0;}
