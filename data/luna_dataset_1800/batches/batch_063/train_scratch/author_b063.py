import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd(); out=root/'data/luna_dataset_1800/batches/batch_063'; p=root/'data/luna_dataset_1800/export_auto_a4d20abf23f4af72/train.jsonl'
rows=[json.loads(x) for x in p.read_text().splitlines()]; parent=next(x for x in rows if x['candidate_id']=='b022_train_strint_01')
base=parent['exact_answer_files']; ckey='main.c'; source=base[ckey]
insert='''
typedef struct { uint32_t address; uint32_t network; uint32_t broadcast; uint32_t mask; uint32_t prefix; } CidrPlan;
static bool parse_cidr(const char* text,CidrPlan* out) {
    if(!text || !out) { return false; }
    const char* slash=strchr(text,'/');
    if(!slash || slash==text || strchr(slash+1,'/')) { return false; }
    size_t address_len=(size_t)(slash-text);
    if(address_len>=16U) { return false; }
    char address_text[16];
    memcpy(address_text,text,address_len);
    address_text[address_len]='\\0';
    uint32_t address=0U;
    if(!parse_ipv4(address_text,&address)) { return false; }
    const char* prefix_text=slash+1;
    if(*prefix_text<'0' || *prefix_text>'9') { return false; }
    for(const char* c=prefix_text;*c!='\\0';c++) {
        if(*c<'0' || *c>'9') { return false; }
    }
    char* end=NULL;
    uint32_t prefix=0U;
    if(strint_to_uint32(prefix_text,&end,&prefix,10U)!=StrintParseNoError || !end || *end!='\\0' || prefix>32U) { return false; }
    uint32_t mask=(prefix==0U)?0U:(0xFFFFFFFFU << (32U-prefix));
    CidrPlan staged={0};
    staged.address=address;
    staged.prefix=prefix;
    staged.mask=mask;
    staged.network=address & mask;
    staged.broadcast=staged.network | ~mask;
    *out=staged;
    return true;
}
static bool cidr_contains(const CidrPlan* plan,uint32_t address) {
    return plan && ((address & plan->mask)==plan->network);
}
static void expect_bad_cidr(const char* text,CidrPlan* output) {
    CidrPlan before=*output;
    furi_check(!parse_cidr(text,output));
    furi_check(memcmp(&before,output,sizeof(before))==0);
}
'''
source=source.replace('int32_t b022_train_strint_01_app(void* p) {',insert+'\nint32_t b022_train_strint_01_app(void* p) {')
source=source.replace('    return 0;\n}', '''    CidrPlan plan={0};
    furi_check(parse_cidr("192.168.1.7/24",&plan));
    furi_check(plan.address==0xC0A80107U && plan.prefix==24U);
    furi_check(plan.mask==0xFFFFFF00U && plan.network==0xC0A80100U && plan.broadcast==0xC0A801FFU);
    furi_check(cidr_contains(&plan,0xC0A80100U));
    furi_check(cidr_contains(&plan,0xC0A801FFU));
    furi_check(!cidr_contains(&plan,0xC0A80200U));
    furi_check(parse_cidr("10.0.0.4/31",&plan));
    furi_check(plan.network==0x0A000004U && plan.broadcast==0x0A000005U);
    furi_check(cidr_contains(&plan,0x0A000005U) && !cidr_contains(&plan,0x0A000006U));
    furi_check(parse_cidr("203.0.113.9/32",&plan));
    furi_check(plan.network==0xCB007109U && plan.broadcast==0xCB007109U);
    furi_check(cidr_contains(&plan,0xCB007109U) && !cidr_contains(&plan,0xCB007108U));
    furi_check(parse_cidr("198.51.100.23/0",&plan));
    furi_check(plan.network==0U && plan.broadcast==0xFFFFFFFFU && cidr_contains(&plan,0xFFFFFFFFU));
    expect_bad_cidr("192.168.1.7/33",&plan);
    expect_bad_cidr("192.168.1.7/",&plan);
    expect_bad_cidr("192.168.1.7/+24",&plan);
    expect_bad_cidr("192.168.1.7/ 24",&plan);
    expect_bad_cidr("192.168.1.7/24x",&plan);
    expect_bad_cidr("192.168.1.7/24/1",&plan);
    expect_bad_cidr("192.168.1.999/24",&plan);
    furi_check(plan.prefix==0U && plan.network==0U && plan.broadcast==0xFFFFFFFFU);
    return 0;
}''')
seed={k:parent[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')}
seed.update({'candidate_id':'b063_train_extend_ipv4_cidr_planner','developer_prompt':'Extend the accepted strict IPv4 parser into a transactional CIDR network planner. Preserve the parent’s strict dotted-decimal IPv4 behavior. Parse `<IPv4>/<prefix>` with exactly one slash and an unsigned ASCII decimal prefix from 0 through 32; reject signs, whitespace, suffixes, extra separators, and invalid IPv4 without changing the previous plan. Compute address, mask, network, and broadcast. Verify `192.168.1.7/24` gives mask `0xFFFFFF00`, network `0xC0A80100`, broadcast `0xC0A801FF`, and membership includes both subnet endpoints but excludes `192.168.2.0`. Cover `/31` and `/32` as exact bit-prefix networks, and `/0` as the full address space. Include invalid `/33`, missing/extra slash, malformed prefix, and invalid address with prior-plan preservation. Return complete files.','architectural_explanation':'The parent strictly parses an IPv4 address but has no network-prefix interpretation. This extension adds a bounded CIDR parser that validates the suffix before committing a staged plan, derives a mask with explicit /0 handling to avoid undefined shifts, and exposes network-membership testing. Independent fixed masks and boundary cases validate /0, /31, /32, plus rollback on malformed input.'})
files=dict(base); files[ckey]=source; seed['exact_answer_files']=files
RawCandidateSeed.model_validate(seed)
row={'base_files':base,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':parent['candidate_id'],'scenario':'Strict IPv4 CIDR planner with subnet boundaries','seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':'Preserve strict IPv4 parsing and add transactional CIDR validation, mask/network/broadcast derivation, /0-/31-/32 handling and membership checks.'}
(out/'train_candidates.jsonl').write_text(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
print('schema valid',len(source))
