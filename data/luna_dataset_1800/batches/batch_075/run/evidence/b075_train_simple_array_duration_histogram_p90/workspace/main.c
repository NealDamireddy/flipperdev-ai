#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
typedef struct { uint32_t bins[4]; uint32_t p90; } DurationSummary;
static bool summarize_durations(const SimpleArray* samples,DurationSummary* output) {
    if(!samples || !output) { return false; }
    size_t count=(size_t)simple_array_get_count(samples);
    if(count==0U || count>16U) { return false; }
    uint32_t sorted[16];
    for(size_t i=0U;i<count;i++) {
        uint32_t value=*(const uint32_t*)simple_array_cget(samples,(uint32_t)i);
        sorted[i]=value;
    }
    for(size_t i=1U;i<count;i++) {
        uint32_t key=sorted[i];
        size_t j=i;
        while(j>0U && sorted[j-1U]>key) {
            sorted[j]=sorted[j-1U];
            j--;
        }
        sorted[j]=key;
    }
    DurationSummary staged={.bins={0U,0U,0U,0U},.p90=0U};
    for(size_t i=0U;i<count;i++) {
        uint32_t value=sorted[i];
        if(value<100U) { staged.bins[0]++; }
        else if(value<500U) { staged.bins[1]++; }
        else if(value<1000U) { staged.bins[2]++; }
        else { staged.bins[3]++; }
    }
    size_t rank=(count*90U+99U)/100U;
    if(rank==0U) { rank=1U; }
    staged.p90=sorted[rank-1U];
    *output=staged;
    return true;
}
int32_t b075_duration_histogram_app(void* p) {
    UNUSED(p);
    const SimpleArrayConfig config={.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(uint32_t)};
    SimpleArray* samples=simple_array_alloc(&config);
    simple_array_init(samples,10U);
    const uint32_t values[]={10U,20U,30U,40U,50U,60U,70U,80U,90U,1000U};
    for(uint32_t i=0U;i<10U;i++) {
        *(uint32_t*)simple_array_get(samples,i)=values[i];
    }
    DurationSummary summary={.bins={0U,0U,0U,0U},.p90=0U};
    furi_check(summarize_durations(samples,&summary));
    furi_check(summary.bins[0]==9U && summary.bins[1]==0U && summary.bins[2]==0U && summary.bins[3]==1U);
    furi_check(summary.p90==90U);
    DurationSummary previous=summary;
    furi_check(!summarize_durations(NULL,&summary));
    furi_check(summary.p90==previous.p90 && summary.bins[0]==previous.bins[0] && summary.bins[3]==previous.bins[3]);
    simple_array_free(samples);
    return 0;
}
