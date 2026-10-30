import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd();data=root/'data/luna_dataset_1800';out=data/'batches/batch_067';d=json.load(open(data/'progress.json'));rows=[json.loads(x) for x in open(data/d['export']/'train.jsonl')];parents={x['candidate_id']:x for x in rows}
def make(cid,pid,scenario,prompt,expl,helper,helpermarker,testmarker,tests):
 p=parents[pid];base=p['exact_answer_files'];ckey=next(k for k in base if k.endswith('.c'));src=base[ckey]
 assert helpermarker in src and testmarker in src
 src=src.replace(helpermarker,helper+'\n'+helpermarker).replace(testmarker,tests+'\n'+testmarker)
 seed={k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')};files=dict(base);files[ckey]=src
 seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':expl,'exact_answer_files':files});RawCandidateSeed.model_validate(seed)
 return {'base_files':base,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':pid,'scenario':scenario,'seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':expl}

interval_helper=r'''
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
'''
interval_tests=r'''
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
'''
row1=make('b067_train_extend_simple_array_half_open_interval_merge','b024_train_array_04','Half-open interval union with adjacency policy',
'''Extend the accepted SimpleArray threshold app with a bounded half-open interval union planner. Preserve every parent threshold sorting/classification check. Read up to eight `[start,end)` intervals from SimpleArray; reject empty/reversed intervals and capacity overflow without changing caller output. Sort and merge only overlapping intervals (`next.start < current.end`); retain exactly adjacent ranges as separate. For input `[10,14), [1,4), [4,6), [3,11), [20,22), [14,16)`, verify output `[1,14), [14,16), [20,22)` and stable ordering. Then inject an invalid interval and verify the previously committed merged list/count remain unchanged. State endpoint semantics explicitly.''',
'''The parent sorts scalar thresholds. This extension sorts structured half-open intervals from an actual SimpleArray, merges strict overlaps while preserving adjacent boundaries, and stages all output so invalid intervals cannot partially replace a prior result.''',interval_helper,'int32_t b024_train_array_04_app(void* p) {','    simple_array_free(thresholds);',interval_tests)

log_helper=r'''
typedef struct { uint32_t warnings; uint32_t errors; } SeverityTotals;
static bool parse_log_timestamp(const char* text,size_t length,uint32_t* value) {
    if(length==0U || !value) { return false; }
    uint32_t staged=0U;
    for(size_t i=0U;i<length;i++) {
        if(text[i]<'0' || text[i]>'9') { return false; }
        uint32_t digit=(uint32_t)(text[i]-'0');
        if(staged>(UINT32_MAX-digit)/10U) { return false; }
        staged=staged*10U+digit;
    }
    *value=staged;
    return true;
}
static bool filter_log_window(const char* input,uint32_t begin,uint32_t end,FuriString* output,SeverityTotals* totals) {
    if(!input || !output || !totals || begin>=end) { return false; }
    char staged[256];
    size_t used=0U;
    SeverityTotals counts={0U,0U};
    size_t total=strlen(input);
    size_t pos=0U;
    while(pos<total) {
        size_t line_end=pos;
        while(line_end<total && input[line_end]!='\n') { line_end++; }
        if(line_end==pos || line_end-pos>=96U || (line_end+1U==total && line_end<total)) { return false; }
        const char* first=memchr(input+pos,'|',line_end-pos);
        const char* second=first?memchr(first+1,'|',(size_t)((input+line_end)-(first+1))):NULL;
        if(!first || !second || first==input+pos || second==first+1 || second+1==input+line_end || memchr(second+1,'|',(size_t)((input+line_end)-(second+1)))!=NULL) { return false; }
        uint32_t timestamp=0U;
        if(!parse_log_timestamp(input+pos,(size_t)(first-(input+pos)),&timestamp)) { return false; }
        bool warning=(size_t)(second-first)==5U && memcmp(first+1,"WARN",4U)==0;
        bool error=(size_t)(second-first)==6U && memcmp(first+1,"ERROR",5U)==0;
        bool info=(size_t)(second-first)==5U && memcmp(first+1,"INFO",4U)==0;
        if(!warning && !error && !info) { return false; }
        if(timestamp>=begin && timestamp<end && !info) {
            size_t line_length=line_end-pos;
            size_t needed=line_length+(used?1U:0U);
            if(needed>sizeof(staged)-1U-used) { return false; }
            if(used) { staged[used++]='\n'; }
            memcpy(staged+used,input+pos,line_length);
            used+=line_length;
            if(warning) { counts.warnings++; }
            if(error) { counts.errors++; }
        }
        pos=(line_end<total)?line_end+1U:line_end;
    }
    staged[used]='\0';
    furi_string_set_str(output,staged);
    *totals=counts;
    return true;
}
'''
log_tests=r'''
    FuriString* filtered=furi_string_alloc_set_str("previous-filter");
    SeverityTotals totals={7U,8U};
    const char* records="10|INFO|boot\n12|WARN|low battery\n15|ERROR|reset\n20|WARN|late";
    furi_check(filter_log_window(records,12U,20U,filtered,&totals));
    furi_check(furi_string_equal_str(filtered,"12|WARN|low battery\n15|ERROR|reset"));
    furi_check(totals.warnings==1U && totals.errors==1U);
    const char* malformed[]={"12|NOTICE|unknown","12x|WARN|bad time","12|WARN|","12|WARN|ok\n"};
    for(size_t i=0U;i<sizeof(malformed)/sizeof(malformed[0]);i++) {
        furi_string_set_str(filtered,"preserved");
        totals=(SeverityTotals){7U,8U};
        furi_check(!filter_log_window(malformed[i],0U,30U,filtered,&totals));
        furi_check(furi_string_equal_str(filtered,"preserved"));
        furi_check(totals.warnings==7U && totals.errors==8U);
    }
    furi_check(!filter_log_window(records,20U,12U,filtered,&totals));
    furi_string_free(filtered);
'''
row2=make('b067_train_extend_string_log_severity_time_window','b005_train_str_01','Bounded severity log filtering over a time window',
'''Extend the accepted status-log app with an atomic line-oriented severity filter. Preserve the parent snapshots and checksum. Parse bounded records in `decimal_timestamp|INFO|message`, `...|WARN|...`, or `...|ERROR|...` form. Select only WARN and ERROR records in half-open time window `[begin,end)`, preserve input order, and return warning/error counts. For the supplied four-line log and window `[12,20)`, retain exactly the WARN at 12 and ERROR at 15; timestamp 20 is excluded. Reject malformed timestamps, unknown severity, empty messages, overlong lines, trailing empty lines, or reversed windows without changing prior output or counts.''',
'''The parent formats a fixed status log. This extension parses line boundaries, validates timestamp and severity for every record, filters by a half-open time window, and atomically publishes the retained lines and severity totals only if the entire log is valid.''',log_helper,'int32_t b005_train_str_01_app(void* p) {','    str_buffer_clear_all_clones(&snapshots);',log_tests)

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in (row1,row2)))
print('schema-valid rows',2)

overlay_helper=r'''
typedef struct { char key[16]; char value[32]; } OverlayPair;
typedef struct { OverlayPair pairs[3]; size_t count; } StringOverlay;
static bool overlay_known_key(const char* key) {
    return strcmp(key,"mode")==0 || strcmp(key,"path")==0 || strcmp(key,"label")==0;
}
static bool parse_escaped_overlay(const char* text,StringOverlay* output) {
    if(!text || !output || *text=='\0') { return false; }
    StringOverlay staged={0};
    size_t pos=0U;
    size_t text_len=strlen(text);
    while(pos<text_len) {
        char key[16]={0};
        char value[32]={0};
        size_t key_len=0U;
        size_t value_len=0U;
        bool in_value=false;
        while(pos<text_len && text[pos]!=';') {
            char ch=text[pos++];
            if(ch=='\\') {
                if(pos>=text_len) { return false; }
                ch=text[pos++];
                if(ch!=';' && ch!='=' && ch!='\\') { return false; }
            } else if(ch=='=') {
                if(in_value) { return false; }
                in_value=true;
                continue;
            }
            if(!in_value) {
                if(key_len>=sizeof(key)-1U) { return false; }
                key[key_len++]=ch;
            } else {
                if(value_len>=sizeof(value)-1U) { return false; }
                value[value_len++]=ch;
            }
        }
        if(key_len==0U || value_len==0U || !in_value || !overlay_known_key(key)) { return false; }
        size_t index=0U;
        while(index<staged.count && strcmp(staged.pairs[index].key,key)!=0) { index++; }
        if(index==staged.count) {
            if(staged.count>=3U) { return false; }
            staged.count++;
            strcpy(staged.pairs[index].key,key);
        }
        strcpy(staged.pairs[index].value,value);
        if(pos<text_len) {
            pos++;
            if(pos==text_len) { return false; }
        }
    }
    *output=staged;
    return true;
}
static const char* overlay_value(const StringOverlay* overlay,const char* key) {
    if(!overlay || !key) { return NULL; }
    for(size_t i=0U;i<overlay->count;i++) {
        if(strcmp(overlay->pairs[i].key,key)==0) { return overlay->pairs[i].value; }
    }
    return NULL;
}
'''
overlay_tests=r'''
    StringOverlay overlay={0};
    overlay.count=1U;
    strcpy(overlay.pairs[0].key,"label");
    strcpy(overlay.pairs[0].value,"previous");
    furi_check(parse_escaped_overlay("mode=eco;path=/ext/a\\=b;mode=turbo",&overlay));
    furi_check(overlay.count==2U);
    furi_check(strcmp(overlay.pairs[0].key,"mode")==0 && strcmp(overlay.pairs[0].value,"turbo")==0);
    furi_check(strcmp(overlay.pairs[1].key,"path")==0 && strcmp(overlay.pairs[1].value,"/ext/a=b")==0);
    const char* bad_overlays[]={"mode=eco;unknown=x","mode=eco;path=bad\\q","mode=eco;path=tail\\","mode=eco;","mode=","mode=eco;path=x;label=y;extra=q"};
    for(size_t i=0U;i<sizeof(bad_overlays)/sizeof(bad_overlays[0]);i++) {
        StringOverlay before=overlay;
        furi_check(!parse_escaped_overlay(bad_overlays[i],&overlay));
        furi_check(overlay.count==before.count);
        for(size_t j=0U;j<before.count;j++) {
            furi_check(strcmp(overlay.pairs[j].key,before.pairs[j].key)==0);
            furi_check(strcmp(overlay.pairs[j].value,before.pairs[j].value)==0);
        }
    }
    furi_check(strcmp(overlay_value(&overlay,"mode"),"turbo")==0);
'''
row3=make('b067_train_extend_escaped_config_overlay_last_wins','b019_train_config_transaction_01','Escaped string configuration overlay with stable last-wins duplicates',
'''Extend the accepted integer settings transaction with an atomic string key/value overlay parser. Preserve the parent's valid integer batch and overflow rollback results. Accept only `mode`, `path`, and `label`; parse semicolon-separated pairs with one unescaped `=`, allowing backslash escapes only for `;`, `=`, and backslash. Duplicate keys use last value while retaining the key's original insertion position. Verify `mode=eco;path=/ext/a\\=b;mode=turbo` yields two entries in order `mode`, `path`, with mode `turbo` and path `/ext/a=b`. Reject unknown keys, malformed escapes, empty values, trailing separators, and an unknown fourth key atomically without changing the previous overlay.''',
'''The accepted parent applies numeric SET operations to fixed slots with batch rollback. This extension handles a distinct text-overlay grammar with limited escaping and documented last-wins duplicate semantics; staging prevents partial publication when any later pair is malformed or outside the allowlist.''',overlay_helper,'bool b019_train_config_transaction_01_run(ConfigBatchReport* report) {','    return 0;\n}',overlay_tests)
allrows=[row1,row2,row3]
(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in allrows))
print('schema-valid rows',len(allrows))
