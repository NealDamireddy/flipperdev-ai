import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd();data=root/'data/luna_dataset_1800';out=data/'batches/batch_075';d=json.load(open(data/'progress.json'));rows=[json.loads(x) for x in open(data/d['export']/'train.jsonl')];parents={x['candidate_id']:x for x in rows}
def make(cid,pid,scenario,prompt,expl,fam,c):
 p=parents[pid];seed={k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')};seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':expl,'exact_answer_files':{'application.fam':fam,'main.c':c},'initial_broken_files':{}});RawCandidateSeed.model_validate(seed);return {'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'scenario':scenario}

merge_fam='''App(\n    appid="b075_csv_keyed_merge",\n    name="CSV Keyed Snapshot Merger",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_csv_keyed_merge_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
merge_c=r'''#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>
typedef struct { FuriString* key; int32_t value; } Entry;
static void entry_init(SimpleArrayElement* e) {
    Entry* x=(Entry*)e;
    x->key=furi_string_alloc();
    x->value=0;
}
static void entry_reset(SimpleArrayElement* e) {
    Entry* x=(Entry*)e;
    furi_string_free(x->key);
    x->key=NULL;
    x->value=0;
}
static void entry_copy(SimpleArrayElement* e,const SimpleArrayElement* other) {
    Entry* d=(Entry*)e;
    const Entry* s=(const Entry*)other;
    furi_string_set(d->key,s->key);
    d->value=s->value;
}
static const SimpleArrayConfig entry_config={.init=entry_init,.reset=entry_reset,.copy=entry_copy,.type_size=sizeof(Entry)};
typedef struct { char key[16]; int32_t value; } StagedEntry;
static bool parse_signed_field(const char* text,size_t length,int32_t* value) {
    if(length==0U || length>=16U || !value) { return false; }
    size_t i=0U;
    bool negative=false;
    if(text[i]=='-') {
        negative=true;
        i++;
    }
    if(i==length) { return false; }
    int64_t magnitude=0;
    for(;i<length;i++) {
        if(text[i]<'0' || text[i]>'9') { return false; }
        magnitude=magnitude*10+(int64_t)(text[i]-'0');
        if(magnitude>2147483648LL) { return false; }
    }
    int64_t result=negative?-magnitude:magnitude;
    if(result<INT32_MIN || result>INT32_MAX) { return false; }
    *value=(int32_t)result;
    return true;
}
static bool merge_csv_sources(const char* base,const char* overlay,SimpleArray* table,size_t* used) {
    if(!base || !overlay || !table || !used || *used>4U) { return false; }
    StagedEntry staged[4]={
        {.key={0},.value=0},
        {.key={0},.value=0},
        {.key={0},.value=0},
        {.key={0},.value=0},
    };
    for(size_t i=0U;i<*used;i++) {
        const Entry* entry=(const Entry*)simple_array_cget(table,(uint32_t)i);
        const char* key=furi_string_get_cstr(entry->key);
        size_t len=strlen(key);
        if(len==0U || len>=sizeof(staged[i].key)) { return false; }
        memcpy(staged[i].key,key,len+1U);
        staged[i].value=entry->value;
    }
    const char* inputs[]={base,overlay};
    size_t count=*used;
    for(size_t source=0U;source<2U;source++) {
        size_t total=strlen(inputs[source]);
        size_t pos=0U;
        while(pos<total) {
            size_t end=pos;
            while(end<total && inputs[source][end]!='\n') { end++; }
            if(end==pos) { return false; }
            const char* comma=memchr(inputs[source]+pos,',',end-pos);
            if(!comma || comma==inputs[source]+pos || memchr(comma+1,',',(size_t)((inputs[source]+end)-(comma+1)))!=NULL) { return false; }
            size_t key_len=(size_t)(comma-(inputs[source]+pos));
            if(key_len>=sizeof(staged[0].key)) { return false; }
            for(size_t i=0U;i<key_len;i++) {
                char ch=inputs[source][pos+i];
                if(!((ch>='A'&&ch<='Z')||(ch>='a'&&ch<='z')||(ch>='0'&&ch<='9')||ch=='_')) { return false; }
            }
            int32_t value=0;
            if(!parse_signed_field(comma+1U,(size_t)((inputs[source]+end)-(comma+1)),&value)) { return false; }
            char key[16];
            memcpy(key,inputs[source]+pos,key_len);
            key[key_len]='\0';
            size_t index=0U;
            while(index<count && strcmp(staged[index].key,key)!=0) { index++; }
            if(index==count) {
                if(count>=4U) { return false; }
                memcpy(staged[index].key,key,key_len+1U);
                count++;
            }
            staged[index].value=value;
            pos=(end<total)?end+1U:end;
        }
    }
    for(size_t i=0U;i<count;i++) {
        Entry* entry=(Entry*)simple_array_get(table,(uint32_t)i);
        furi_string_set_str(entry->key,staged[i].key);
        entry->value=staged[i].value;
    }
    for(size_t i=count;i<4U;i++) {
        Entry* entry=(Entry*)simple_array_get(table,(uint32_t)i);
        furi_string_reset(entry->key);
        entry->value=0;
    }
    *used=count;
    return true;
}
static bool entry_is(const SimpleArray* table,size_t i,const char* key,int32_t value) {
    const Entry* entry=(const Entry*)simple_array_cget(table,(uint32_t)i);
    return furi_string_equal_str(entry->key,key) && entry->value==value;
}
int32_t b075_csv_keyed_merge_app(void* p) {
    UNUSED(p);
    SimpleArray* table=simple_array_alloc(&entry_config);
    simple_array_init(table,4U);
    size_t used=0U;
    furi_check(merge_csv_sources("TEMP,42\nVOLT,3300","VOLT,3400\nRSSI,-54\nTEMP,45",table,&used));
    furi_check(used==3U && entry_is(table,0U,"TEMP",45) && entry_is(table,1U,"VOLT",3400) && entry_is(table,2U,"RSSI",-54));
    SimpleArray* snapshot=simple_array_alloc(&entry_config);
    simple_array_init(snapshot,4U);
    simple_array_copy(snapshot,table);
    const char* bad_overlays[]={"TEMP,1\nBADROW","TEMP,2147483648","A,1\nB,2\nC,3\nD,4\nE,5"};
    for(size_t i=0U;i<sizeof(bad_overlays)/sizeof(bad_overlays[0]);i++) {
        furi_check(!merge_csv_sources("TEMP,99",bad_overlays[i],table,&used));
        furi_check(used==3U && entry_is(table,0U,"TEMP",45) && entry_is(table,1U,"VOLT",3400) && entry_is(table,2U,"RSSI",-54));
    }
    furi_check(entry_is(snapshot,0U,"TEMP",45) && entry_is(snapshot,1U,"VOLT",3400) && entry_is(snapshot,2U,"RSSI",-54));
    simple_array_free(snapshot);
    simple_array_free(table);
    return 0;
}
'''
rows_out=[]
rows_out.append(make('b075_train_csv_keyed_snapshot_merge','b024_train_array_02','Stable keyed CSV snapshot merge with overlay precedence','''Create a complete external app merging two bounded newline-delimited `KEY,signed_integer` snapshots into a keyed SimpleArray table. Preserve first-seen key order across base then overlay sources; later duplicate keys replace values without moving the key. Accept up to four unique ASCII alphanumeric/underscore keys. Parse signed int32 values strictly and commit the final table only after both sources validate. For base `TEMP,42` and `VOLT,3300`, overlay `VOLT,3400`, `RSSI,-54`, `TEMP,45`, verify ordered output `TEMP=45`, `VOLT=3400`, `RSSI=-54`. Reject malformed later rows, overflow, and capacity excess atomically; preserve a copied pre-failure snapshot. Use owned FuriString keys with balanced SimpleArray callbacks.''','This merges two imported snapshots into a bounded keyed table. The importer stages the stable key order and rightmost values across both sources, rejecting malformed rows before committing any owned key/value record. A separate SimpleArray copy verifies deep-copy ownership after failed overlays.','''App(\n    appid="b075_csv_keyed_merge",\n    name="CSV Keyed Snapshot Merger",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_csv_keyed_merge_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',merge_c))

frag_fam='''App(\n    appid="b075_fragment_reassembly",\n    name="Bounded Fragment Reassembler",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_fragment_reassembly_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
frag_c=r'''#include <furi.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>
typedef struct { SimpleArray* bytes; uint8_t present; } Reassembly;
typedef struct { uint8_t offset; uint8_t length; const uint8_t* data; } Fragment;
static bool apply_fragment(Reassembly* state,const Fragment* fragment) {
    if(!state || !state->bytes || !fragment || !fragment->data || fragment->length==0U || simple_array_get_count(state->bytes)!=6U) { return false; }
    if((uint16_t)fragment->offset+(uint16_t)fragment->length>6U) { return false; }
    uint8_t staged[6];
    uint8_t mask=state->present;
    for(uint8_t i=0U;i<6U;i++) {
        staged[i]=*(const uint8_t*)simple_array_cget(state->bytes,i);
    }
    for(uint8_t i=0U;i<fragment->length;i++) {
        uint8_t position=(uint8_t)(fragment->offset+i);
        uint8_t bit=(uint8_t)(1U<<position);
        if((mask&bit)!=0U && staged[position]!=fragment->data[i]) { return false; }
        staged[position]=fragment->data[i];
        mask=(uint8_t)(mask|bit);
    }
    for(uint8_t i=0U;i<6U;i++) {
        *(uint8_t*)simple_array_get(state->bytes,i)=staged[i];
    }
    state->present=mask;
    return true;
}
static bool reassembly_complete(const Reassembly* state) { return state && state->present==0x3FU; }
int32_t b075_fragment_reassembly_app(void* p) {
    UNUSED(p);
    SimpleArray* bytes=simple_array_alloc(&simple_array_config_uint8_t);
    simple_array_init(bytes,6U);
    Reassembly state={.bytes=bytes,.present=0U};
    const uint8_t tail[]={0xFFU,0x41U,0x00U};
    const uint8_t middle[]={0x00U,0x17U};
    const uint8_t head[]={0xD2U};
    Fragment f_tail={.offset=3U,.length=3U,.data=tail};
    Fragment f_middle={.offset=1U,.length=2U,.data=middle};
    Fragment f_head={.offset=0U,.length=1U,.data=head};
    furi_check(apply_fragment(&state,&f_tail) && !reassembly_complete(&state));
    furi_check(apply_fragment(&state,&f_middle) && !reassembly_complete(&state));
    furi_check(apply_fragment(&state,&f_middle));
    const uint8_t conflict[]={0x00U,0x18U};
    Fragment f_conflict={.offset=1U,.length=2U,.data=conflict};
    uint8_t prior_mask=state.present;
    uint8_t before_conflict[6];
    for(uint8_t i=0U;i<6U;i++) {
        before_conflict[i]=*(const uint8_t*)simple_array_cget(bytes,i);
    }
    furi_check(!apply_fragment(&state,&f_conflict) && state.present==prior_mask);
    for(uint8_t i=0U;i<6U;i++) {
        furi_check(*(const uint8_t*)simple_array_cget(bytes,i)==before_conflict[i]);
    }
    furi_check(apply_fragment(&state,&f_head) && reassembly_complete(&state));
    const uint8_t expected[]={0xD2U,0x00U,0x17U,0xFFU,0x41U,0x00U};
    for(uint8_t i=0U;i<6U;i++) {
        furi_check(*(const uint8_t*)simple_array_cget(bytes,i)==expected[i]);
    }
    const uint8_t bad[]={0xAAU,0xBBU};
    Fragment f_outside={.offset=5U,.length=2U,.data=bad};
    prior_mask=state.present;
    furi_check(!apply_fragment(&state,&f_outside) && state.present==prior_mask);
    simple_array_free(bytes);
    return 0;
}
'''
rows_out.append(make('b075_train_simple_array_fragment_reassembly','b024_train_array_03','Transactional out-of-order byte-fragment reassembly','''Create a complete external app reassembling a fixed six-byte diagnostic payload from bounded out-of-order fragments stored in SimpleArray. Apply fragments at offsets 3, 1, then 0; identical repeated bytes are idempotent, but a conflicting overlap or out-of-range fragment is rejected without changing buffer bytes or received mask. Report complete only when every byte is present. Verify final bytes are `D2 00 17 FF 41 00`, including both NUL payload bytes, and ensure incomplete states never claim completion. Use the public fixed SimpleArray byte API; do not invent resizing, networking, or hardware transport.''','The fixed six-byte buffer is paired with a presence bitmask. Each fragment is validated against a stack copy, identical overlaps are accepted idempotently, conflicting overlaps fail without mutation, and completion requires all six bits. This is a memory-only packet reconstruction utility with no transport claims.','''App(\n    appid="b075_fragment_reassembly",\n    name="Bounded Fragment Reassembler",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_fragment_reassembly_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',frag_c))

dur_fam='''App(\n    appid="b075_duration_histogram",\n    name="Duration Histogram Summary",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_duration_histogram_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
dur_c=r'''#include <furi.h>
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
'''
rows_out.append(make('b075_train_simple_array_duration_histogram_p90','b024_train_array_01','Duration histogram and nearest-rank P90','''Create a complete external app summarizing a fixed set of on-device operation durations stored in SimpleArray. Use four half-open bins: `<100`, `[100,500)`, `[500,1000)`, and `>=1000` milliseconds. Also compute nearest-rank P90 as `ceil(0.90*n)` in sorted ascending order without modifying the source array. For `[10,20,30,40,50,60,70,80,90,1000]`, verify bin counts `[9,0,0,1]` and P90 `90`. Reject a null sample array without replacing the previous summary; SimpleArray itself requires a positive initialized count. State the percentile convention explicitly.''','This workflow combines bounded histogram bucket counts with a nearest-rank percentile computed from a local sorted copy, keeping source samples unchanged. The P90 convention and exact bin boundaries are explicit, and empty input preserves the previous result.','''App(\n    appid="b075_duration_histogram",\n    name="Duration Histogram Summary",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b075_duration_histogram_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',dur_c))

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in rows_out))
print('schema-valid rows',len(rows_out))
