import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd();data=root/'data/luna_dataset_1800';out=data/'batches/batch_071';d=json.load(open(data/'progress.json'));rows=[json.loads(x) for x in open(data/d['export']/'train.jsonl')];parents={x['candidate_id']:x for x in rows}
def build(cid,pid,scenario,prompt,expl,helper,helpermarker,testmarker,tests):
 p=parents[pid];base=p['exact_answer_files'];ckey=next(k for k in base if k.endswith('.c'));src=base[ckey];assert helpermarker in src and testmarker in src
 src=src.replace(helpermarker,helper+'\n'+helpermarker).replace(testmarker,tests+'\n'+testmarker)
 seed={k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')};files=dict(base);files[ckey]=src
 seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':expl,'exact_answer_files':files});RawCandidateSeed.model_validate(seed)
 return {'base_files':base,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':pid,'scenario':scenario,'seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':expl}

range_helper=r'''
static int compare_versions(Version left,Version right) {
    if(left.major!=right.major) { return left.major<right.major?-1:1; }
    if(left.minor!=right.minor) { return left.minor<right.minor?-1:1; }
    if(left.patch!=right.patch) { return left.patch<right.patch?-1:1; }
    return 0;
}
static bool parse_version_strict(const char* text,Version* output) {
    if(!text || !output) { return false; }
    size_t dots=0U;
    size_t digits=0U;
    for(size_t i=0U;text[i]!='\0';i++) {
        if(text[i]=='.') {
            if(digits==0U || dots>=2U) { return false; }
            dots++;
            digits=0U;
        } else if(text[i]>='0' && text[i]<='9') {
            digits++;
        } else {
            return false;
        }
    }
    if(dots!=2U || digits==0U) { return false; }
    Version staged={0};
    if(!parse_version(text,&staged)) { return false; }
    *output=staged;
    return true;
}
static bool parse_constraint(const char* text,size_t length,bool* is_lower,bool* inclusive,Version* bound) {
    if(!text || !is_lower || !inclusive || !bound || length<6U) { return false; }
    size_t pos=0U;
    char first=text[pos++];
    if(first!='>' && first!='<') { return false; }
    bool equal=false;
    if(pos<length && text[pos]=='=') {
        equal=true;
        pos++;
    }
    char version_text[32];
    size_t version_len=length-pos;
    if(version_len==0U || version_len>=sizeof(version_text)) { return false; }
    memcpy(version_text,text+pos,version_len);
    version_text[version_len]='\0';
    Version parsed={0};
    if(!parse_version_strict(version_text,&parsed)) { return false; }
    *is_lower=(first=='>');
    *inclusive=equal;
    *bound=parsed;
    return true;
}
static bool version_matches_range(const char* version_text,const char* range_text,bool* matches) {
    if(!version_text || !range_text || !matches) { return false; }
    Version candidate={0};
    if(!parse_version_strict(version_text,&candidate)) { return false; }
    const char* comma=strchr(range_text,',');
    if(!comma || strchr(comma+1,',')) { return false; }
    bool first_lower=false,first_inclusive=false,second_lower=false,second_inclusive=false;
    Version first={0},second={0};
    size_t first_len=(size_t)(comma-range_text);
    if(!parse_constraint(range_text,first_len,&first_lower,&first_inclusive,&first) || !parse_constraint(comma+1,strlen(comma+1),&second_lower,&second_inclusive,&second) || first_lower==second_lower) { return false; }
    Version lower=first_lower?first:second;
    Version upper=first_lower?second:first;
    bool include_lower=first_lower?first_inclusive:second_inclusive;
    bool include_upper=first_lower?second_inclusive:first_inclusive;
    int bounds=compare_versions(lower,upper);
    if(bounds>0 || (bounds==0 && !(include_lower && include_upper))) { return false; }
    int low_cmp=compare_versions(candidate,lower);
    int high_cmp=compare_versions(candidate,upper);
    bool result=(low_cmp>0 || (low_cmp==0 && include_lower)) && (high_cmp<0 || (high_cmp==0 && include_upper));
    *matches=result;
    return true;
}
'''
range_tests=r'''
    bool matches=false;
    furi_check(version_matches_range("2.10.3",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("2.9.0",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("3.0.0",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.8.9",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.10.3",">2.10.3,<=2.10.4",&matches) && !matches);
    furi_check(version_matches_range("2.10.4",">2.10.3,<=2.10.4",&matches) && matches);
    const char* bad_versions[]={"+2.10.3"," 2.10.3","2.10","2.10.3x"};
    for(size_t i=0U;i<sizeof(bad_versions)/sizeof(bad_versions[0]);i++) {
        matches=true;
        furi_check(!version_matches_range(bad_versions[i],">=2.0.0,<3.0.0",&matches));
        furi_check(matches);
    }
    furi_check(version_matches_range("2.0.0",">=2.0.0,<=2.0.0",&matches) && matches);
    const char* bad_ranges[]={">=2.0.0",">=3.0.0,<2.0.0",">=+2.0.0,<3.0.0",">=2.0.0,<3.0.0,<=4.0.0",">2.0.0,<=2.0.0"};
    for(size_t i=0U;i<sizeof(bad_ranges)/sizeof(bad_ranges[0]);i++) {
        matches=true;
        furi_check(!version_matches_range("2.5.0",bad_ranges[i],&matches));
        furi_check(matches);
    }
'''
row1=build('b071_train_extend_semver_compatibility_window','b022_train_strint_02','Strict semantic-version compatibility range selection',
'''Extend the accepted three-component version comparator with a strict two-bound compatibility-range evaluator. Preserve the parent's `2.10.3 > 2.9.9` and trailing-component checks. Accept exactly two comma-separated constraints, one lower (`>` or `>=`) and one upper (`<` or `<=`), each with exactly three ASCII-decimal components. Verify `>=2.9.0,<3.0.0` includes 2.9.0 and 2.10.3 but excludes 2.8.9 and 3.0.0; verify an exclusive lower and inclusive upper boundary separately. Reject signs, whitespace, malformed components, missing/extra constraints, reversed bounds, and equal bounds unless both sides include the single version; preserve the prior match output on invalid input.''',
'''The parent compares two version triples. This extension evaluates a strict bounded compatibility window, enforcing one lower and one upper operator, lexical ASCII component validation, and explicit open/closed endpoint semantics before updating the match result.''',range_helper,'int32_t b022_train_strint_02_app(void* p) {','    furi_check(!parse_version("2.10.3.1", &current));',range_tests)

encode_helper=r'''
static bool uri_unreserved(unsigned char byte) {
    return (byte>='A' && byte<='Z') || (byte>='a' && byte<='z') || (byte>='0' && byte<='9') || byte=='-' || byte=='.' || byte=='_' || byte=='~';
}
static bool encode_uri_component(const char* input,FuriString* output) {
    if(!input || !output) { return false; }
    static const char hex[]="0123456789ABCDEF";
    char staged[193];
    size_t used=0U;
    size_t length=strlen(input);
    for(size_t i=0U;i<length;i++) {
        unsigned char byte=(unsigned char)input[i];
        size_t needed=uri_unreserved(byte)?1U:3U;
        if(needed>sizeof(staged)-1U-used) { return false; }
        if(needed==1U) { staged[used++]=(char)byte; }
        else {
            staged[used++]='%';
            staged[used++]=hex[byte>>4];
            staged[used++]=hex[byte&0x0FU];
        }
    }
    staged[used]='\0';
    furi_string_set_str(output,staged);
    return true;
}
'''
encode_tests=r'''
    FuriString* encoded=furi_string_alloc_set_str("prior-encoding");
    FuriString* decoded_roundtrip=furi_string_alloc();
    furi_check(encode_uri_component("a b+c/é",encoded));
    furi_check(furi_string_equal_str(encoded,"a%20b%2Bc%2F%C3%A9"));
    furi_check(decode_percent_text(furi_string_get_cstr(encoded),decoded_roundtrip,&decode_offset));
    furi_check(furi_string_equal_str(decoded_roundtrip,"a b+c/é"));
    char exact_encoded[65];
    memset(exact_encoded,'/',64U);
    exact_encoded[64]='\0';
    furi_check(encode_uri_component(exact_encoded,encoded));
    furi_check(furi_string_size(encoded)==192U);
    char too_much_encoded[66];
    memset(too_much_encoded,'/',65U);
    too_much_encoded[65]='\0';
    furi_string_set_str(encoded,"keep-encoding");
    furi_check(!encode_uri_component(too_much_encoded,encoded));
    furi_check(furi_string_equal_str(encoded,"keep-encoding"));
    furi_string_free(decoded_roundtrip);
    furi_string_free(encoded);
'''
row2=build('b071_train_extend_percent_encode_component','b065_train_extend_percent_decode_transaction','Canonical URI component percent encoder',
'''Extend the accepted bounded percent decoder with the inverse URI-component encoder. Preserve every decoder success/error and the explicit `%00` rejection contract. Pass only ASCII letters, digits, `-`, `.`, `_`, and `~`; encode every other non-NUL C-string byte as uppercase `%HH`, including space, plus, slash, and each UTF-8 byte. Do not apply HTML-form `+` conversion or Unicode normalization. Verify `a b+c/é` encodes as `a%20b%2Bc%2F%C3%A9` and round-trips through the parent's decoder. Accept exactly 64 slash bytes into the 192-byte encoded bound and reject 65 bytes without changing prior output.''',
'''The parent strictly decodes percent triplets. This extension implements the complementary bytewise encoder with an explicit RFC3986 unreserved set, uppercase hex, and a fixed output bound; its known UTF-8 and reserved-character vector is independently checked and decoded back through the parent.''',encode_helper,'int32_t b005_train_str_01_app(void* p) {','    str_buffer_clear_all_clones(&snapshots);',encode_tests)

crc_tests=r'''
    const uint8_t binary_record[]={0xD2U,0x00U,0x17U,0xFFU,0x41U,0x00U};
    uint32_t prefix_crc=crc32_calc_buffer(0U,binary_record,3U);
    furi_check(prefix_crc==0xF29FBD8BU);
    uint32_t continued_crc=crc32_calc_buffer(prefix_crc,binary_record+3U,3U);
    furi_check(continued_crc==0x74003908U);
    furi_check(crc32_calc_buffer(0U,binary_record,sizeof(binary_record))==0x74003908U);
'''
row3=build('b071_train_extend_crc_binary_checkpoint_record','b005_train_str_01','Binary telemetry CRC checkpoint and continuation',
'''Extend the accepted status-log app with a binary telemetry CRC checkpoint example. Preserve the parent's formatted snapshots and checksum assertion. Process the explicit six-byte record `{D2,00,17,FF,41,00}` using the pinned buffer CRC API: assert the independent first-three-byte checkpoint `0xF29FBD8B`, continue from that checkpoint over the remaining three bytes and assert `0x74003908`, and independently assert the one-shot full-record result is the same known value. The NUL bytes are payload and must be included by explicit lengths. Do not claim file I/O or use self-comparison as the only oracle.''',
'''The parent checks a formatted text log checksum. This extension verifies a binary record containing embedded NUL bytes with an independently computed prefix checkpoint and final CRC, then confirms seeded continuation matches the known whole-record result.''','', 'int32_t b005_train_str_01_app(void* p) {','    str_buffer_clear_all_clones(&snapshots);',crc_tests)

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in (row1,row2,row3)))
print('schema-valid rows',3)
