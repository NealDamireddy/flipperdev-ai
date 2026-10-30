#include <furi.h>
#include <furi/core/thread.h>
#include <stdint.h>
typedef struct { const uint8_t* data; size_t n; uint32_t value; } ByteJob;
typedef struct { uint32_t word; uint32_t value; } BitJob;
static int32_t checksum(void* context){ByteJob* j=context;if(!j||!j->data)return -1;j->value=0U;for(size_t i=0;i<j->n;i++)j->value=(j->value<<1)^j->data[i];return 0;}
static int32_t popcount(void* context){BitJob* j=context;if(!j)return -1;uint32_t x=j->word;j->value=0U;while(x){j->value+=x&1U;x>>=1;}return 0;}
int32_t b038_train_worker_handle_reuse_app(void* p){
 UNUSED(p);const uint8_t packet[]={0x12U,0x34U,0x56U};ByteJob first={.data=packet,.n=COUNT_OF(packet)};BitJob second={.word=0xF0A50001U};
 FuriThread* t=furi_thread_alloc_ex("packet-check",2048U,checksum,&first);furi_check(t);furi_thread_set_priority(t,FuriThreadPriorityNormal);
 furi_thread_start(t);furi_check(furi_thread_join(t));furi_check(furi_thread_get_state(t)==FuriThreadStateStopped);
 furi_check(furi_thread_get_return_code(t)==0&&first.value==0x126U);
 furi_thread_set_name(t,"bit-count");furi_thread_set_callback(t,popcount);furi_thread_set_context(t,&second);furi_thread_set_priority(t,FuriThreadPriorityLow);
 furi_thread_start(t);furi_check(furi_thread_join(t));furi_check(furi_thread_get_return_code(t)==0&&second.value==9U);
 furi_thread_free(t);return 0;
}
