import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd();data=root/'data/luna_dataset_1800';out=data/'batches/batch_069';d=json.load(open(data/'progress.json'));selected=[json.loads(x) for x in open(data/d['export']/'train.jsonl')];parents={x['candidate_id']:x for x in selected}
def build(cid,pid,scenario,prompt,explanation,helper,helper_marker,test_marker,tests):
 p=parents[pid];base=p['exact_answer_files'];ckey=next(k for k in base if k.endswith('.c'));src=base[ckey]
 assert helper_marker in src and test_marker in src
 src=src.replace(helper_marker,helper+'\n'+helper_marker).replace(test_marker,tests+'\n'+test_marker)
 seed={k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')}; files=dict(base);files[ckey]=src
 seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':explanation,'exact_answer_files':files});RawCandidateSeed.model_validate(seed)
 return {'base_files':base,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':pid,'scenario':scenario,'seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':explanation}

q8_helper=r'''
static bool parse_gain_q8_decimal(const char* text,uint16_t* output) {
    if(!text || !output || *text=='\0') { return false; }
    uint64_t whole=0U;
    uint32_t fractional=0U;
    size_t fractional_digits=0U;
    size_t integer_digits=0U;
    bool after_dot=false;
    bool saw_digit=false;
    for(size_t i=0U;text[i]!='\0';i++) {
        char ch=text[i];
        if(ch=='.' && !after_dot) { after_dot=true; continue; }
        if(ch<'0' || ch>'9') { return false; }
        saw_digit=true;
        if(!after_dot) {
            uint32_t digit=(uint32_t)(ch-'0');
            if(whole>255U || whole>(UINT32_MAX-digit)/10U) { return false; }
            whole=whole*10U+digit;
            integer_digits++;
        } else {
            if(fractional_digits>=3U) { return false; }
            fractional=fractional*10U+(uint32_t)(ch-'0');
            fractional_digits++;
        }
    }
    if(!saw_digit || integer_digits==0U || (after_dot && fractional_digits==0U)) { return false; }
    while(fractional_digits<3U) { fractional*=10U; fractional_digits++; }
    uint64_t milli=whole*1000U+fractional;
    if(milli>255996U) { return false; }
    uint64_t q8=(milli*256U+500U)/1000U;
    if(q8>UINT16_MAX) { return false; }
    *output=(uint16_t)q8;
    return true;
}
'''
q8_tests=r'''
    uint16_t parsed_gain=0U;
    furi_check(parse_gain_q8_decimal("1.25",&parsed_gain) && parsed_gain==320U);
    Calibration* channel_three=(Calibration*)simple_array_get(table,1U);
    channel_three->gain_q8=parsed_gain;
    furi_check(convert_sample(table,3U,100U,&converted) && converted==117);
    furi_check(parse_gain_q8_decimal("255.996",&parsed_gain) && parsed_gain==UINT16_MAX);
    const char* bad_gain[]={"","+1","-1",".5","1.","1.0000","255.997","256","1e2"," 1"};
    for(size_t i=0U;i<sizeof(bad_gain)/sizeof(bad_gain[0]);i++) {
        parsed_gain=77U;
        furi_check(!parse_gain_q8_decimal(bad_gain[i],&parsed_gain));
        furi_check(parsed_gain==77U);
    }
'''
row1=build('b069_train_extend_calibration_decimal_q8_input','b028_train_array_01','Strict decimal gain input for Q8 calibration',
'''Extend the accepted SimpleArray sensor calibration app with a strict decimal parser for nonnegative Q8.8 gain input. Preserve the parent's full-range conversion and unknown-channel rollback checks. Parse an ASCII decimal with an integer part and optional one-to-three fractional digits, no sign, whitespace, exponent, or trailing unit. Convert to Q8.8 by nearest integer rounding; constrain the requested decimal to at most 255.996 so the full uint16 Q8 range is representable. Verify `1.25` maps to 320 and produces the same channel-3 sample result, and `255.996` maps to UINT16_MAX. Reject malformed precision and values above the domain without changing the prior parsed output.''',
'''The parent uses already-encoded uint16 Q8 gains. This extension adds a strict textual decimal-to-Q8 configuration path with integer-only rounding and full-range bounds; it then uses the parsed value in the existing SimpleArray calibration conversion, preserving its signed offset and unknown-channel behavior.''',q8_helper,'int32_t b028_train_array_01_app(void* p) {','    simple_array_free(table);',q8_tests)

median_helper=r'''
static bool median_twice_u8(const SimpleArray* window,uint16_t* median_twice) {
    if(!window || !median_twice) { return false; }
    size_t count=(size_t)simple_array_get_count(window);
    if(count==0U || count>8U) { return false; }
    uint8_t sorted[8];
    for(size_t i=0U;i<count;i++) {
        sorted[i]=*(const uint8_t*)simple_array_cget(window,(uint32_t)i);
    }
    for(size_t i=1U;i<count;i++) {
        uint8_t key=sorted[i];
        size_t j=i;
        while(j>0U && sorted[j-1U]>key) { sorted[j]=sorted[j-1U]; j--; }
        sorted[j]=key;
    }
    uint16_t result=0U;
    if(count%2U==1U) { result=(uint16_t)sorted[count/2U]*2U; }
    else { result=(uint16_t)sorted[count/2U-1U]+(uint16_t)sorted[count/2U]; }
    *median_twice=result;
    return true;
}
static bool outside_median_deadband(uint8_t sample,uint16_t median_twice,uint16_t deadband_twice) {
    uint16_t sample_twice=(uint16_t)sample*2U;
    uint16_t delta=(sample_twice>median_twice)?(sample_twice-median_twice):(median_twice-sample_twice);
    return delta>deadband_twice;
}
'''
median_tests=r'''
    const uint8_t robust_values[]={10U,12U,14U,250U};
    for(uint32_t i=0U;i<4U;i++) { *(uint8_t*)simple_array_get(window,i)=robust_values[i]; }
    uint16_t median_times_two=0U;
    furi_check(median_twice_u8(window,&median_times_two) && median_times_two==26U);
    furi_check(outside_median_deadband(250U,median_times_two,100U));
    furi_check(!outside_median_deadband(14U,median_times_two,100U));
    furi_check(simple_array_get_count(window)==4U);
'''
row2=build('b069_train_extend_sensor_window_robust_median','b024_train_array_01','Robust median and outlier check for sensor window',
'''Extend the accepted four-sample circular sensor window app with a robust median estimator and deadband outlier decision. Preserve the parent's latest-four min/max/integer-mean checks. After that check, load `[10,12,14,250]` into the same SimpleArray window, compute the median in doubled units so even-count medians retain half-unit precision, and flag a sample only when its distance exceeds 50. Verify the median is 13, the 250 sample is an outlier, the 14 sample is not, and the source window count remains four. Use bounded local sorting; do not change the SimpleArray contents while computing the statistic.''',
'''The parent maintains a four-value ring and reports min, max and mean. This extension computes the robust median from a sorted local copy, represents half-unit medians without truncation, and applies an explicit deviation threshold to detect a spike while leaving the ring untouched.''',median_helper,'int32_t b024_train_array_01_app(void* p) {','    simple_array_free(window);',median_tests)

slug_helper=r'''
static bool profile_name_to_slug(const FuriString* input,FuriString* output) {
    if(!input || !output || !valid_profile_name(input)) { return false; }
    char staged[33];
    size_t used=0U;
    bool pending_separator=false;
    for(size_t i=0U;i<furi_string_size(input);i++) {
        unsigned char ch=(unsigned char)furi_string_get_char(input,i);
        if(ch>=0x80U) { return false; }
        if((ch>='A' && ch<='Z') || (ch>='a' && ch<='z') || (ch>='0' && ch<='9')) {
            if(pending_separator && used>0U) { staged[used++]='-'; }
            pending_separator=false;
            if(used>=sizeof(staged)-1U) { return false; }
            if(ch>='A' && ch<='Z') { ch=(unsigned char)(ch-'A'+'a'); }
            staged[used++]=(char)ch;
        } else if(ch==' ' || ch=='_' || ch=='-') {
            pending_separator=true;
        } else {
            return false;
        }
    }
    if(used==0U) { return false; }
    staged[used]='\0';
    furi_string_set_str(output,staged);
    return true;
}
'''
slug_tests=r'''
    FuriString* slug_input=furi_string_alloc_set_str(" H__S -2 ");
    FuriString* slug=furi_string_alloc_set_str("old-slug");
    furi_check(profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"é");
    furi_check(valid_profile_name(slug_input));
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"A/B");
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"---");
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_free(slug);
    furi_string_free(slug_input);
'''
row3=build('b069_train_extend_profile_ascii_slug','b026_train_str_01','Validated profile label to stable filesystem slug',
'''Extend the accepted UTF-8 profile-name validator with a separate ASCII filename-slug conversion. Preserve all parent Unicode/control-character validation and stored-name rollback checks. For a valid ASCII label, lowercase letters, keep digits, collapse each run of spaces/underscores/hyphens into one internal hyphen, and trim separator runs at both ends. Verify ` H__S -2 ` becomes `h-s-2`. Reject non-ASCII labels, punctuation such as `/`, and separator-only names without changing the previous slug. This conversion is intentionally ASCII-only and does not claim Unicode normalization or transliteration.''',
'''The parent validates and stores Unicode profile labels. This extension adds an explicit ASCII-only derivative for filenames: it lowercases letters, collapses a defined set of separators, rejects punctuation/non-ASCII without altering the stored profile, and commits a slug only after validation.''',slug_helper,'int32_t b026_train_str_01_app(void* p) {','    furi_string_free(candidate);',slug_tests)

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in (row1,row2,row3)))
print('schema-valid rows',3)
