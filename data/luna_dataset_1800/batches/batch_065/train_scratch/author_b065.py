import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd(); data=root/'data/luna_dataset_1800'; out=data/'batches/batch_065'
d=json.load(open(data/'progress.json')); rows=[json.loads(x) for x in open(data/d['export']/'train.jsonl')]
parents={x['candidate_id']:x for x in rows}
def make(cid,parent_id,scenario,prompt,explanation,helper,helper_marker,tests_marker,tests):
    p=parents[parent_id]; files=p['exact_answer_files']; ckey=next(k for k in files if k.endswith('.c')); source=files[ckey]
    source=source.replace(helper_marker,helper+'\n'+helper_marker)
    source=source.replace(tests_marker,tests+'\n'+tests_marker)
    # alternative insertion marker immediately before app final return for parents without summary
    if source==files[ckey]: raise RuntimeError('no source changed '+cid)
    seed={k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')}
    answer=dict(files); answer[ckey]=source
    seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':explanation,'exact_answer_files':answer})
    RawCandidateSeed.model_validate(seed)
    row={'base_files':files,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':parent_id,'scenario':scenario,'seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':explanation}
    return row

# CSV: quoted comma and doubled-quote parser, all-or-nothing FuriString outputs.
csv_helper=r'''
static bool parse_csv_three(const char* text,FuriString* fields[3],size_t* error_offset) {
    if(!text || !fields || !fields[0] || !fields[1] || !fields[2] || !error_offset) { return false; }
    char staged[3][32]={{0}};
    size_t lengths[3]={0U,0U,0U};
    size_t pos=0U;
    size_t text_len=strlen(text);
    for(size_t field=0U;field<3U;field++) {
        bool quoted=(pos<text_len && text[pos]=='"');
        if(quoted) { pos++; }
        bool closed=!quoted;
        while(pos<text_len) {
            char ch=text[pos];
            if(quoted && ch=='"') {
                if(pos+1U<text_len && text[pos+1U]=='"') {
                    ch='"';
                    pos+=2U;
                } else {
                    pos++;
                    closed=true;
                    break;
                }
            } else if(!quoted && ch==',') {
                break;
            } else if(!quoted && ch=='"') {
                *error_offset=pos;
                return false;
            } else {
                pos++;
            }
            if(lengths[field]>=31U) {
                *error_offset=pos;
                return false;
            }
            staged[field][lengths[field]++]=ch;
        }
        if(!closed) {
            *error_offset=text_len;
            return false;
        }
        if(lengths[field]==0U) {
            *error_offset=pos;
            return false;
        }
        if(quoted && pos<text_len && text[pos]!=',') {
            *error_offset=pos;
            return false;
        }
        if(field<2U) {
            if(pos>=text_len || text[pos]!=',') {
                *error_offset=pos;
                return false;
            }
            pos++;
        } else if(pos!=text_len) {
            *error_offset=pos;
            return false;
        }
    }
    for(size_t i=0U;i<3U;i++) {
        staged[i][lengths[i]]='\0';
    }
    for(size_t i=0U;i<3U;i++) {
        furi_string_set_str(fields[i],staged[i]);
    }
    *error_offset=text_len;
    return true;
}
'''
csv_tests=r'''
    FuriString* csv_fields[3]={furi_string_alloc_set_str("old0"),furi_string_alloc_set_str("old1"),furi_string_alloc_set_str("old2")};
    size_t csv_offset=0U;
    furi_check(parse_csv_three("\"fan, left\",42,\"ready, stable\"",csv_fields,&csv_offset));
    furi_check(furi_string_equal_str(csv_fields[0],"fan, left"));
    furi_check(furi_string_equal_str(csv_fields[1],"42"));
    furi_check(furi_string_equal_str(csv_fields[2],"ready, stable"));
    furi_check(parse_csv_three("\"fan\"\"mode\",3,started",csv_fields,&csv_offset));
    furi_check(furi_string_equal_str(csv_fields[0],"fan\"mode"));
    const char* bad_csv[]={"\"fan,42,up","fan\"mode,3,up","fan,3,up,extra","\"fan\"x,3,up","fan,,up","12345678901234567890123456789012,3,ok"};
    for(size_t i=0U;i<sizeof(bad_csv)/sizeof(bad_csv[0]);i++) {
        furi_string_set_str(csv_fields[0],"keep0");
        furi_string_set_str(csv_fields[1],"keep1");
        furi_string_set_str(csv_fields[2],"keep2");
        furi_check(!parse_csv_three(bad_csv[i],csv_fields,&csv_offset));
        furi_check(furi_string_equal_str(csv_fields[0],"keep0"));
        furi_check(furi_string_equal_str(csv_fields[1],"keep1"));
        furi_check(furi_string_equal_str(csv_fields[2],"keep2"));
    }
    for(size_t i=0U;i<3U;i++) { furi_string_free(csv_fields[i]); }
'''
# Parent has single-record parser helper. Add before it; inject before free call in its entry.
row1=make('b065_train_extend_csv_quoted_atomic_import','b005_train_str_02','Quoted three-column CSV import',
'''Extend the accepted semicolon telemetry utility with a bounded three-column CSV importer. Preserve all parent single-record checks. Parse exactly three nonempty fields; support commas inside quoted fields and doubled quotes (`""`) inside a quoted field. Reject quotes inside unquoted fields, unterminated quotes, characters after a closing quote, empty fields, excess columns and overlong fields. Stage all three results and update the three existing FuriString outputs only after the whole row validates. Verify `"fan, left",42,"ready, stable"` and `"fan""mode",3,started`, then test every rejection leaves all three prior output strings intact. Do not treat backslash as a CSV escape.''',
'''The parent splits one semicolon record. This extension implements the CSV quoting state machine for three columns, including doubled quote unescaping, and stages fixed-size fields so malformed later columns cannot partially overwrite caller outputs.''',csv_helper,'int32_t b005_train_str_02_app(void* p) {','furi_string_free(summary);',csv_tests)

# Percent decoder. Parent b005_str_01 status log builder; preserve original checksum.
percent_helper=r'''
static int hex_nibble_ascii(char ch) {
    if(ch>='0' && ch<='9') { return ch-'0'; }
    if(ch>='a' && ch<='f') { return ch-'a'+10; }
    if(ch>='A' && ch<='F') { return ch-'A'+10; }
    return -1;
}
static bool decode_percent_text(const char* input,FuriString* output,size_t* error_offset) {
    if(!input || !output || !error_offset) { return false; }
    char staged[64];
    size_t length=0U;
    size_t input_len=strlen(input);
    for(size_t pos=0U;pos<input_len;pos++) {
        unsigned char byte=(unsigned char)input[pos];
        if(input[pos]=='%') {
            if(pos+2U>=input_len) { *error_offset=pos; return false; }
            int hi=hex_nibble_ascii(input[pos+1U]);
            int lo=hex_nibble_ascii(input[pos+2U]);
            if(hi<0 || lo<0) { *error_offset=pos; return false; }
            byte=(unsigned char)((unsigned int)hi*16U+(unsigned int)lo);
            if(byte==0U) { *error_offset=pos; return false; }
            pos+=2U;
        }
        if(length>=sizeof(staged)-1U) { *error_offset=pos; return false; }
        staged[length++]=(char)byte;
    }
    staged[length]='\0';
    furi_string_set_str(output,staged);
    *error_offset=input_len;
    return true;
}
'''
percent_tests=r'''
    FuriString* decoded=furi_string_alloc_set_str("prior");
    size_t decode_offset=0U;
    furi_check(decode_percent_text("name%3Dflipper%20zero+ok",decoded,&decode_offset));
    furi_check(furi_string_equal_str(decoded,"name=flipper zero+ok"));
    const char* invalid_encoded[]={"abc%","abc%A","abc%2G","abc%00","abc%20%00"};
    for(size_t i=0U;i<sizeof(invalid_encoded)/sizeof(invalid_encoded[0]);i++) {
        furi_string_set_str(decoded,"stable");
        furi_check(!decode_percent_text(invalid_encoded[i],decoded,&decode_offset));
        furi_check(furi_string_equal_str(decoded,"stable"));
    }
    char exact_capacity[64];
    memset(exact_capacity,'x',63U);
    exact_capacity[63]='\0';
    furi_check(decode_percent_text(exact_capacity,decoded,&decode_offset));
    furi_check(furi_string_size(decoded)==63U);
    char too_long[65];
    memset(too_long,'y',64U);
    too_long[64]='\0';
    furi_string_set_str(decoded,"stable-long");
    furi_check(!decode_percent_text(too_long,decoded,&decode_offset));
    furi_check(furi_string_equal_str(decoded,"stable-long"));
    furi_string_free(decoded);
'''
row2=make('b065_train_extend_percent_decode_transaction','b005_train_str_01','Strict percent decoding with NUL rejection',
'''Extend the accepted status-log app with a transactional percent decoder for a configuration value. Preserve the parent formatted snapshots and checksum. Decode `%HH` pairs using ASCII hexadecimal and leave literal `+` as plus (this is URI component decoding, not form decoding). Reject an incomplete triplet, nonhex digit, decoded NUL, or output exceeding 63 bytes; on any error retain the prior FuriString value. Verify `name%3Dflipper%20zero+ok` becomes `name=flipper zero+ok`, and reject `%`, `%A`, `%2G`, `%00`, and an embedded `%00` after valid output bytes.''',
'''The parent formats and checks a log string. This extension adds a bounded transactional percent decoder with an explicit embedded-NUL policy; it decodes into stack staging memory and commits the FuriString only after every escape and capacity check passes.''',percent_helper,'int32_t b005_train_str_01_app(void* p) {','    str_buffer_clear_all_clones(&snapshots);',percent_tests)

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in (row1,row2)))
print('schema-valid rows',2)

array_helper=r'''
static bool stable_unique_first_indices(const SimpleArray* input,size_t* first_indices,size_t capacity,size_t* unique_count) {
    if(!input || !first_indices || !unique_count) { return false; }
    size_t count=(size_t)simple_array_get_count(input);
    if(count>capacity) { return false; }
    size_t used=0U;
    for(size_t i=0U;i<count;i++) {
        const TelemetryRecord* current=(const TelemetryRecord*)simple_array_cget(input,(uint32_t)i);
        bool seen=false;
        for(size_t j=0U;j<used;j++) {
            const TelemetryRecord* prior=(const TelemetryRecord*)simple_array_cget(input,(uint32_t)first_indices[j]);
            if(furi_string_equal(prior->label,current->label)) { seen=true; break; }
        }
        if(!seen) { first_indices[used++]=i; }
    }
    *unique_count=used;
    return true;
}
'''
array_tests=r'''
    SimpleArray* readings=simple_array_alloc(&record_config);
    simple_array_init(readings,5U);
    const char* labels[]={"TEMP","VOLT","TEMP","RSSI","VOLT"};
    const int32_t values[]={42,3300,99,-54,5000};
    for(uint32_t i=0U;i<5U;i++) {
        TelemetryRecord* item=(TelemetryRecord*)simple_array_get(readings,i);
        furi_string_set_str(item->label,labels[i]);
        item->value=values[i];
    }
    size_t first_indices[5]={0U,0U,0U,0U,0U};
    size_t unique_count=0U;
    furi_check(stable_unique_first_indices(readings,first_indices,5U,&unique_count));
    furi_check(unique_count==3U && first_indices[0]==0U && first_indices[1]==1U && first_indices[2]==3U);
    const TelemetryRecord* first_temp=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[0]);
    const TelemetryRecord* first_volt=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[1]);
    const TelemetryRecord* first_rssi=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[2]);
    furi_check(furi_string_equal_str(first_temp->label,"TEMP") && first_temp->value==42);
    furi_check(furi_string_equal_str(first_volt->label,"VOLT") && first_volt->value==3300);
    furi_check(furi_string_equal_str(first_rssi->label,"RSSI") && first_rssi->value==-54);
    furi_check(simple_array_get_count(readings)==5U);
    simple_array_free(readings);
'''
row3=make('b065_train_extend_array_stable_first_record_dedup','b024_train_array_02','Stable first-record deduplication over owned telemetry records',
'''Extend the accepted SimpleArray owned-record snapshot app with stable deduplication by record label. Preserve the parent's deep-copy snapshot checks. Load these five records in order: `TEMP=42`, `VOLT=3300`, `TEMP=99`, `RSSI=-54`, `VOLT=5000`. Return the indices of the first occurrence of each distinct label in encounter order and verify they are `[0,1,3]`, retaining the first values 42, 3300, and -54. Do not mutate or compact the source SimpleArray; prove its count remains five and both later duplicate records remain present. The comparison key is the complete label string. Use only the existing SimpleArray public API and proper owned-string teardown.''',
'''The parent demonstrates deep-copy ownership for two records. This extension scans an owned-record SimpleArray and produces a stable index view of first occurrences by full label. It deliberately does not mutate or compact the source, and fixed checks prove later duplicate values remain available while the chosen first values and encounter order are stable.''',array_helper,'int32_t b024_train_array_02_app(void* p) {','    simple_array_free(snapshot);',array_tests)
rows=[row1,row2,row3]
(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in rows))
print('schema-valid rows',len(rows))
