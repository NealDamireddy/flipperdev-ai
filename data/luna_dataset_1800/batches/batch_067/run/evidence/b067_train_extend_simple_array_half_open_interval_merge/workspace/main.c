#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>


typedef struct { uint16_t start; uint16_t end; } HalfOpenInterval;
static bool merge_intervals(const SimpleArray* input,HalfOpenInterval* output,size_t capacity,size_t* output_count) {
    if(!input || !output || !output_count) { return false; }
    size_t count=(size_t)simple_array_get_count(input);
    if(count>capacity || count>8U) { return false; }
    HalfOpenInterval staged[8];
    for(size_t i=0U;i<count;i++) {
        const HalfOpenInterval* item=(const HalfOpenInterval*)simple_array_cget(input,(uint32_t)i);
        if(item->start>=item->end) { return false; }
        staged[i]=*item;
    }
    for(size_t i=1U;i<count;i++) {
        HalfOpenInterval key=staged[i];
        size_t j=i;
        while(j>0U && (staged[j-1U].start>key.start || (staged[j-1U].start==key.start && staged[j-1U].end>key.end))) {
            staged[j]=staged[j-1U];
            j--;
        }
        staged[j]=key;
    }
    HalfOpenInterval merged[8];
    size_t used=0U;
    for(size_t i=0U;i<count;i++) {
        if(used==0U || staged[i].start>=merged[used-1U].end) {
            merged[used++]=staged[i];
        } else if(staged[i].end>merged[used-1U].end) {
            merged[used-1U].end=staged[i].end;
        }
    }
    for(size_t i=0U;i<used;i++) { output[i]=merged[i]; }
    *output_count=used;
    return true;
}

int32_t b024_train_array_04_app(void* p) {
    UNUSED(p);
    const uint16_t source[] = {42U, 10U, 50U, 20U, 32U};
    SimpleArray* thresholds = simple_array_alloc(&((const SimpleArrayConfig){.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(uint16_t)}));
    simple_array_init(thresholds, 5U);
    for(uint32_t i = 0; i < 5U; i++) *(uint16_t*)simple_array_get(thresholds, i) = source[i];
    for(uint32_t i = 1U; i < 5U; i++) {
        uint16_t key = *(uint16_t*)simple_array_get(thresholds, i); uint32_t j = i;
        while(j > 0U && *(uint16_t*)simple_array_get(thresholds, j - 1U) > key) {
            *(uint16_t*)simple_array_get(thresholds, j) = *(uint16_t*)simple_array_get(thresholds, j - 1U); j--;
        }
        *(uint16_t*)simple_array_get(thresholds, j) = key;
    }
    uint16_t sample = 37U; uint32_t band = 0U;
    while(band < simple_array_get_count(thresholds) && *(const uint16_t*)simple_array_cget(thresholds, band) < sample) band++;
    furi_check(band == 3U);
    furi_check(*(const uint16_t*)simple_array_cget(thresholds, 2U) == 32U);
    furi_check(*(const uint16_t*)simple_array_cget(thresholds, 3U) == 42U);

    const SimpleArrayConfig interval_config={.init=NULL,.reset=NULL,.copy=NULL,.type_size=sizeof(HalfOpenInterval)};
    SimpleArray* ranges=simple_array_alloc(&interval_config);
    simple_array_init(ranges,6U);
    const HalfOpenInterval raw[]={{10U,14U},{1U,4U},{4U,6U},{3U,11U},{20U,22U},{14U,16U}};
    for(uint32_t i=0U;i<6U;i++) { *(HalfOpenInterval*)simple_array_get(ranges,i)=raw[i]; }
    HalfOpenInterval merged[8]={{0U,0U}};
    size_t merged_count=0U;
    furi_check(merge_intervals(ranges,merged,8U,&merged_count));
    furi_check(merged_count==3U);
    furi_check(merged[0].start==1U && merged[0].end==14U);
    furi_check(merged[1].start==14U && merged[1].end==16U);
    furi_check(merged[2].start==20U && merged[2].end==22U);
    HalfOpenInterval before[8];
    memcpy(before,merged,sizeof(merged));
    size_t before_count=merged_count;
    *(HalfOpenInterval*)simple_array_get(ranges,0U)=(HalfOpenInterval){7U,7U};
    furi_check(!merge_intervals(ranges,merged,8U,&merged_count));
    furi_check(merged_count==before_count);
    for(size_t i=0U;i<merged_count;i++) { furi_check(merged[i].start==before[i].start && merged[i].end==before[i].end); }
    simple_array_free(ranges);

    simple_array_free(thresholds);
    return 0;
}
