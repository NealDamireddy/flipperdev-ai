#include <furi.h>
#include <furi/core/thread.h>
#include <stdint.h>
typedef struct { const char* text; uint8_t result[4]; } DecodeJob;
static int digit(char c){return c>='0'&&c<='9'?c-'0':-1;}
static int32_t decode(void* context){DecodeJob* j=context;if(!j||!j->text)return -1;uint8_t staged[4];for(size_t i=0U;i<4U;i++){int op=digit(j->text[i*3U]),value=digit(j->text[i*3U+1U]),sep=(unsigned char)j->text[i*3U+2U];if(op<0||value<0||(i<3U?sep!=';':sep!='\0')||(op!=1&&op!=2&&op!=3))return 7;staged[i]=(uint8_t)(op*10+value);}for(size_t i=0U;i<4U;i++)j->result[i]=staged[i];return 0;}
int32_t b038_train_worker_atomic_validate_app(void* p){
 UNUSED(p);DecodeJob good={.text="12;23;31;14"};for(size_t i=0;i<4U;i++)good.result[i]=0xEEU;DecodeJob bad={.text="12;93;31;14"};for(size_t i=0;i<4U;i++)bad.result[i]=0xEEU;
 FuriThread* t=furi_thread_alloc_ex("command-decode",2048U,decode,&good);furi_check(t);furi_thread_set_priority(t,FuriThreadPriorityNormal);furi_thread_start(t);furi_check(furi_thread_join(t));furi_check(furi_thread_get_return_code(t)==0&&good.result[0]==12U&&good.result[1]==23U&&good.result[2]==31U&&good.result[3]==14U);
 furi_thread_set_context(t,&bad);furi_thread_start(t);furi_check(furi_thread_join(t));furi_check(furi_thread_get_return_code(t)==7);for(size_t i=0;i<4U;i++)furi_check(bad.result[i]==0xEEU);
 furi_thread_free(t);return 0;
}
