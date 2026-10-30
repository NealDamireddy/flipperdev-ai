#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>

typedef struct { FuriString* key; uint32_t last_emitted; uint32_t emitted; uint32_t suppressed; } RateState;
typedef struct { uint32_t emitted[3]; uint32_t suppressed[3]; } RateSummary;
typedef struct { uint32_t timestamp; const char* key; uint8_t severity; } RateEvent;
typedef struct { char key[16]; uint32_t last_emitted; uint32_t emitted; uint32_t suppressed; } RateStage;
static void rate_state_init(SimpleArrayElement* element) {
    RateState* state=(RateState*)element;
    state->key=furi_string_alloc();
    state->last_emitted=0U;
    state->emitted=0U;
    state->suppressed=0U;
}
static void rate_state_reset(SimpleArrayElement* element) {
    RateState* state=(RateState*)element;
    furi_string_free(state->key);
    state->key=NULL;
    state->last_emitted=0U;
    state->emitted=0U;
    state->suppressed=0U;
}
static const SimpleArrayConfig rate_config={.init=rate_state_init,.reset=rate_state_reset,.copy=NULL,.type_size=sizeof(RateState)};
static bool process_rate_events(const RateEvent* events,size_t event_count,SimpleArray* states,size_t* state_count,RateSummary* summary) {
    if(!events || event_count==0U || event_count>8U || !states || !state_count || !summary || *state_count>3U) { return false; }
    RateStage staged[3]={
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
    };
    for(size_t i=0U;i<*state_count;i++) {
        const RateState* live=(const RateState*)simple_array_cget(states,(uint32_t)i);
        const char* key=furi_string_get_cstr(live->key);
        size_t length=strlen(key);
        if(length==0U || length>=sizeof(staged[i].key)) { return false; }
        memcpy(staged[i].key,key,length+1U);
        staged[i].last_emitted=live->last_emitted;
        staged[i].emitted=live->emitted;
        staged[i].suppressed=live->suppressed;
    }
    size_t used=*state_count;
    RateSummary next_summary={.emitted={0U,0U,0U},.suppressed={0U,0U,0U}};
    bool have_time=false;
    uint32_t previous_time=0U;
    for(size_t event_index=0U;event_index<event_count;event_index++) {
        const RateEvent* event=&events[event_index];
        if(!event->key || event->severity>2U || (have_time && event->timestamp<previous_time)) { return false; }
        size_t key_length=strlen(event->key);
        if(key_length==0U || key_length>=sizeof(staged[0].key)) { return false; }
        size_t slot=0U;
        while(slot<used && strcmp(staged[slot].key,event->key)!=0) { slot++; }
        if(slot==used) {
            if(used>=3U) { return false; }
            memcpy(staged[slot].key,event->key,key_length+1U);
            staged[slot].last_emitted=event->timestamp;
            staged[slot].emitted=0U;
            staged[slot].suppressed=0U;
            used++;
            staged[slot].emitted++;
            next_summary.emitted[event->severity]++;
        } else if(event->timestamp<staged[slot].last_emitted) {
            return false;
        } else if(event->timestamp-staged[slot].last_emitted>=10U) {
            staged[slot].last_emitted=event->timestamp;
            staged[slot].emitted++;
            next_summary.emitted[event->severity]++;
        } else {
            staged[slot].suppressed++;
            next_summary.suppressed[event->severity]++;
        }
        previous_time=event->timestamp;
        have_time=true;
    }
    for(size_t i=0U;i<3U;i++) {
        RateState* live=(RateState*)simple_array_get(states,(uint32_t)i);
        if(i<used) {
            furi_string_set_str(live->key,staged[i].key);
            live->last_emitted=staged[i].last_emitted;
            live->emitted=staged[i].emitted;
            live->suppressed=staged[i].suppressed;
        } else {
            furi_string_reset(live->key);
            live->last_emitted=0U;
            live->emitted=0U;
            live->suppressed=0U;
        }
    }
    *state_count=used;
    *summary=next_summary;
    return true;
}
static bool rate_state_matches(const SimpleArray* states,size_t index,const char* key,uint32_t last_emitted,uint32_t emitted,uint32_t suppressed) {
    const RateState* state=(const RateState*)simple_array_cget(states,(uint32_t)index);
    return furi_string_equal_str(state->key,key) && state->last_emitted==last_emitted && state->emitted==emitted && state->suppressed==suppressed;
}
static bool rate_summary_matches(const RateSummary* actual,const RateSummary* expected) {
    for(size_t i=0U;i<3U;i++) {
        if(actual->emitted[i]!=expected->emitted[i] || actual->suppressed[i]!=expected->suppressed[i]) { return false; }
    }
    return true;
}
int32_t b073_rate_limit_aggregation_app(void* p) {
    UNUSED(p);
    SimpleArray* states=simple_array_alloc(&rate_config);
    simple_array_init(states,3U);
    size_t state_count=0U;
    RateSummary summary={.emitted={0U,0U,0U},.suppressed={0U,0U,0U}};
    const RateEvent valid[]={{0U,"radio",1U},{4U,"radio",2U},{10U,"radio",2U},{11U,"battery",0U},{15U,"radio",1U},{21U,"radio",1U}};
    furi_check(process_rate_events(valid,6U,states,&state_count,&summary));
    furi_check(state_count==2U && summary.emitted[0]==1U && summary.emitted[1]==2U && summary.emitted[2]==1U);
    furi_check(summary.suppressed[1]==1U && summary.suppressed[2]==1U);
    furi_check(rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_state_matches(states,1U,"battery",11U,1U,0U));
    RateSummary prior_summary=summary;
    const RateEvent invalid_order[]={{22U,"radio",1U},{21U,"radio",2U}};
    furi_check(!process_rate_events(invalid_order,2U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_state_matches(states,1U,"battery",11U,1U,0U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent too_many_keys[]={{22U,"radio",1U},{23U,"battery",0U},{24U,"sensor",1U},{25U,"timer",2U}};
    furi_check(!process_rate_events(too_many_keys,4U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_state_matches(states,1U,"battery",11U,1U,0U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent invalid_severity[]={{22U,"radio",3U}};
    furi_check(!process_rate_events(invalid_severity,1U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,1U,"battery",11U,1U,0U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent empty_key[]={{22U,"",1U}};
    furi_check(!process_rate_events(empty_key,1U,states,&state_count,&summary));
    const RateEvent long_key[]={{22U,"0123456789ABCDEF",1U}};
    furi_check(!process_rate_events(long_key,1U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent stale_prior_batch[]={{20U,"radio",2U}};
    furi_check(!process_rate_events(stale_prior_batch,1U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent next_batch[]={{31U,"radio",2U}};
    furi_check(process_rate_events(next_batch,1U,states,&state_count,&summary));
    furi_check(summary.emitted[2]==1U && rate_state_matches(states,0U,"radio",31U,4U,2U));
    simple_array_free(states);
    return 0;
}
