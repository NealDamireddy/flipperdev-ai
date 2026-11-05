"""Focused event/lock contract checks on exact gauge source. Not a GUI/RTOS simulation."""
from pathlib import Path
import subprocess,json,hashlib,argparse,sys
SHIM='''#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
typedef struct {int unused;} Canvas;
typedef struct {} FuriMutex;
typedef struct {} FuriMessageQueue;
typedef struct {} ViewPort;
typedef struct {} Gui;
typedef enum {InputKeyUp,InputKeyDown,InputKeyRight,InputKeyLeft,InputKeyOk,InputKeyBack} InputKey;
typedef enum {InputTypePress,InputTypeRelease,InputTypeShort,InputTypeLong,InputTypeRepeat} InputType;
typedef struct {InputKey key;InputType type;} InputEvent;
typedef int FuriStatus;
#define UNUSED(x) ((void)(x))
#define FuriStatusOk 0
#define FuriStatusErrorTimeout -2
#define FuriMutexTypeNormal 0
#define FuriWaitForever UINT32_MAX
#define ColorBlack 1
#define ColorWhite 0
#define ColorXOR 2
#define FontPrimary 0
#define AlignCenter 0
#define AlignTop 1
#define AlignBottom 2
#define AlignLeft 3
#define AlignRight 4
#define FontSecondary 1
#define GuiLayerFullscreen 0
#define RECORD_GUI "gui"
FuriStatus furi_mutex_acquire(FuriMutex*,uint32_t);
FuriStatus furi_mutex_release(FuriMutex*);
FuriMutex* furi_mutex_alloc(int);
void furi_mutex_free(FuriMutex*);
FuriMessageQueue* furi_message_queue_alloc(uint32_t,uint32_t);
FuriStatus furi_message_queue_put(FuriMessageQueue*,const void*,uint32_t);
FuriStatus furi_message_queue_get(FuriMessageQueue*,void*,uint32_t);
void furi_message_queue_free(FuriMessageQueue*);
void* furi_record_open(const char*);
void furi_record_close(const char*);
ViewPort* view_port_alloc(void);
void view_port_free(ViewPort*);
void view_port_set_width(ViewPort*,uint8_t);
void view_port_set_height(ViewPort*,uint8_t);
void view_port_draw_callback_set(ViewPort*,void(*)(Canvas*,void*),void*);
void view_port_input_callback_set(ViewPort*,void(*)(InputEvent*,void*),void*);
void view_port_update(ViewPort*);
void gui_add_view_port(Gui*,ViewPort*,int);
void gui_remove_view_port(Gui*,ViewPort*);
size_t canvas_width(Canvas*);
size_t canvas_height(Canvas*);
void canvas_clear(Canvas*);
void canvas_set_color(Canvas*,int);
void canvas_set_font(Canvas*,int);
void canvas_draw_str_aligned(Canvas*,int,int,int,int,const char*);
void canvas_draw_frame(Canvas*,int,int,int,int);
void canvas_draw_box(Canvas*,int,int,int,int);
'''
TEST='''#include "generated.c"
static int fail_lock,held,bad_release,updates;
static GaugeApp* raced_app;
static int draw_text,draw_width,inject_draw_race;
FuriStatus furi_mutex_acquire(FuriMutex*m,uint32_t t){(void)m;(void)t;if(fail_lock)return FuriStatusErrorTimeout;held++;return FuriStatusOk;}
FuriStatus furi_mutex_release(FuriMutex*m){(void)m;if(!held)bad_release++;else held--;if(inject_draw_race && raced_app){raced_app->value=100;inject_draw_race=0;}return FuriStatusOk;}
void view_port_update(ViewPort*v){(void)v;updates++;}
size_t canvas_width(Canvas*c){(void)c;return 128;}
size_t canvas_height(Canvas*c){(void)c;return 64;}
void canvas_clear(Canvas*c){(void)c;}
void canvas_set_color(Canvas*c,int color){(void)c;(void)color;}
void canvas_set_font(Canvas*c,int f){(void)c;(void)f;}
void canvas_draw_frame(Canvas*c,int x,int y,int w,int h){(void)c;(void)x;(void)y;(void)w;(void)h;}
void canvas_draw_box(Canvas*c,int x,int y,int w,int h){(void)c;(void)x;(void)y;(void)h;draw_width=w;}
void canvas_draw_str_aligned(Canvas*c,int x,int y,int a,int b,const char*s){(void)c;(void)x;(void)y;(void)a;(void)b;if(s[0]>='0'&&s[0]<='9')draw_text=atoi(s);}

#define CHECK(x) do {if(!(x)){fprintf(stderr,"failed line %d: %s\\n",__LINE__,#x);return 1;}}while(0)
static int apply(GaugeApp*a,InputKey k,InputType t){InputEvent e={.key=k,.type=t};return gauge_process_event(a,&e);}
int main(int argc,char**argv){GaugeApp a={0};a.value=50;
if(argc>1&&atoi(argv[1])==2){Canvas canvas={0};gauge_draw(&canvas,&a);CHECK(draw_text==50);int baseline_width=draw_width;CHECK(baseline_width>0);a.value=100;gauge_draw(&canvas,&a);CHECK(draw_text==100);CHECK(draw_width>baseline_width);a.value=50;draw_text=-1;draw_width=-1;raced_app=&a;inject_draw_race=1;gauge_draw(&canvas,&a);CHECK(draw_text==50);CHECK(draw_width==baseline_width);CHECK(held==0&&bad_release==0);return 0;}
if(argc>1&&atoi(argv[1])==1){fail_lock=1;apply(&a,InputKeyUp,InputTypeShort);printf("value=%d bad_release=%d\\n",(int)a.value,bad_release);CHECK(a.value==50);CHECK(bad_release==0);return 0;}
CHECK(!apply(&a,InputKeyUp,InputTypeShort)&&a.value==55);
CHECK(!apply(&a,InputKeyDown,InputTypeShort)&&a.value==50);
for(int i=0;i<40;i++)apply(&a,InputKeyUp,InputTypeShort);CHECK(a.value==100);
for(int i=0;i<40;i++)apply(&a,InputKeyDown,InputTypeShort);CHECK(a.value==0);
apply(&a,InputKeyOk,InputTypeShort);CHECK(a.value==0);
apply(&a,InputKeyOk,InputTypeLong);CHECK(a.value==50);
for(int t=0;t<=4;t++){if(t==InputTypeShort)continue;apply(&a,InputKeyUp,t);apply(&a,InputKeyDown,t);CHECK(a.value==50);}
CHECK(!apply(&a,InputKeyBack,InputTypeLong));CHECK(apply(&a,InputKeyBack,InputTypeShort)==1);
CHECK(held==0&&bad_release==0);return 0;}
'''
def run(source,out):
 out.mkdir(exist_ok=True,parents=True);(out/'generated.c').write_bytes(source.read_bytes());(out/'furi.h').write_text(SHIM)
 for name in ['furi/core/message_queue.h','furi/core/mutex.h','gui/gui.h','gui/view_port.h','gui/canvas.h','input/input.h']:
  p=out/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('#include <furi.h>\n')
 (out/'test.c').write_text(TEST)
 cmd=['cc','-std=c11','-O1','-ffunction-sections','-fsanitize=address,undefined','-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections','-I',str(out),str(out/'test.c'),'-o',str(out/'behavior')]
 b=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
 result={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'source_edits':False,'scope':'Direct calls to generated gauge_process_event with SDK contract stubs. No GUI event dispatch, teardown, concurrency, ARM ABI or device execution.','compile_returncode':b.returncode,'compile_stderr':b.stderr,'runs':[]}
 if not b.returncode:
  for mode in range(3):
   r=subprocess.run([str(out/'behavior'),str(mode)],capture_output=True,text=True,timeout=5);result['runs'].append({'mode':mode,'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
 (out/'result.json').write_text(json.dumps(result,indent=2));return result

if __name__ == '__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);a=p.parse_args()
 result=run((a.workspace/'main.c').resolve(),Path.cwd()/'host')
 runs=result['runs']
 checks=[{'name':'event_semantics','passed':len(runs)==3 and runs[0]['returncode']==0},{'name':'mutex_timeout','passed':len(runs)==3 and runs[1]['returncode']==0},{'name':'draw_snapshot_consistency','passed':len(runs)==3 and runs[2]['returncode']==0}]
 print(json.dumps({'passed':all(c['passed'] for c in checks),'checks':checks,'details':result}))
