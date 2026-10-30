import json, hashlib, sys
from pathlib import Path
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd(); out=root/'data/luna_dataset_1800/batches/batch_061'
selected=root/'data/luna_dataset_1800/export_auto_a4d20abf23f4af72/train.jsonl'
rows=[json.loads(x) for x in selected.read_text().splitlines()]
parent=next(x for x in rows if x['candidate_id']=='b034_train_extend_strint_record_offsets')
base=parent['exact_answer_files']; ckey='b005_train_str_02.c'; src=base[ckey]
needle='int32_t b005_train_str_02_app(void* p) {'
helpers=r'''
typedef struct { ParsedRecord items[3]; size_t count; } RecordTable;
typedef enum { BatchOk, BatchEmptyLine, BatchTooMany, BatchDuplicateName, BatchBadRecord } BatchCode;
typedef struct { BatchCode code; size_t record_index; size_t byte_offset; } BatchError;
static bool apply_record_batch(const char* text, RecordTable* live, BatchError* error) {
    if(!text || !live || !error) { return false; }
    RecordTable staged={0};
    size_t text_len=strlen(text);
    size_t pos=0U;
    while(pos<text_len) {
        size_t end=pos;
        while(end<text_len && text[end]!='\n') { end++; }
        if(end==pos) { *error=(BatchError){BatchEmptyLine,staged.count,pos}; return false; }
        if(staged.count>=3U) { *error=(BatchError){BatchTooMany,staged.count,pos}; return false; }
        size_t line_len=end-pos;
        if(line_len>=32U) { *error=(BatchError){BatchBadRecord,staged.count,pos}; return false; }
        char line[32];
        memcpy(line,text+pos,line_len);
        line[line_len]='\0';
        ParseError parse_error={ParseOk,0U};
        ParsedRecord parsed={0};
        if(!parse_record_atomic(line,&parsed,&parse_error)) {
            *error=(BatchError){BatchBadRecord,staged.count,pos+parse_error.offset};
            return false;
        }
        for(size_t i=0U;i<staged.count;i++) {
            if(strcmp(staged.items[i].name,parsed.name)==0) {
                *error=(BatchError){BatchDuplicateName,staged.count,pos};
                return false;
            }
        }
        staged.items[staged.count++]=parsed;
        if(end==text_len) { pos=end; }
        else { pos=end+1U; }
    }
    if(staged.count==0U) { *error=(BatchError){BatchEmptyLine,0U,0U}; return false; }
    *live=staged;
    *error=(BatchError){BatchOk,staged.count,text_len};
    return true;
}
static void expect_batch_failure(const char* text,RecordTable* live,BatchCode code,size_t index,size_t offset) {
    RecordTable before=*live;
    BatchError error={BatchOk,999U,999U};
    furi_check(!apply_record_batch(text,live,&error));
    furi_check(error.code==code && error.record_index==index && error.byte_offset==offset);
    furi_check(before.count==live->count);
    for(size_t i=0U;i<before.count;i++) {
        furi_check(record_is(&before.items[i],live->items[i].name,live->items[i].reading,live->items[i].status));
    }
}
'''
s=src.replace(needle,helpers+'\n'+needle)
old='''    furi_check(record_is(&committed,"TEMP",42,"OK"));
    furi_string_free(summary);'''
new='''    furi_check(record_is(&committed,"TEMP",42,"OK"));

    RecordTable table={0};
    BatchError batch_error={BatchOk,0U,0U};
    furi_check(apply_record_batch("TEMP;42;OK\\nVOLT;3300;GOOD\\nRSSI;-54;WEAK",&table,&batch_error));
    furi_check(batch_error.code==BatchOk && batch_error.record_index==3U && batch_error.byte_offset==39U);
    furi_check(table.count==3U);
    furi_check(record_is(&table.items[0],"TEMP",42,"OK"));
    furi_check(record_is(&table.items[1],"VOLT",3300,"GOOD"));
    furi_check(record_is(&table.items[2],"RSSI",-54,"WEAK"));
    expect_batch_failure("TEMP;42;OK\\nTEMP;99;BAD",&table,BatchDuplicateName,1U,11U);
    expect_batch_failure("TEMP;42;OK\\nVOLT;3300;GOOD\\nRSSI;5x;WEAK",&table,BatchBadRecord,2U,32U);
    expect_batch_failure("TEMP;42;OK\\nVOLT;3300;GOOD\\nRSSI;-54;WEAK\\nEXTRA;1;OK",&table,BatchTooMany,3U,40U);
    expect_batch_failure("TEMP;42;OK\\n\\nVOLT;3300;GOOD",&table,BatchEmptyLine,1U,11U);
    furi_check(table.count==3U && record_is(&table.items[0],"TEMP",42,"OK"));
    furi_string_free(summary);'''
assert old in s
s=s.replace(old,new)
newid='b061_train_extend_strint_record_batch_transaction'
files=dict(base); files[ckey]=s
seed={k:parent[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')}
seed['candidate_id']=newid
seed['developer_prompt']=("Extend the accepted atomic `name;signed_integer;status` record parser into an all-or-nothing newline-delimited batch importer. Preserve every single-record result and error offset from the parent. Accept exactly three distinct records `TEMP;42;OK`, `VOLT;3300;GOOD`, and `RSSI;-54;WEAK` in input order, reporting record count and the byte offset immediately after the final record. Reject duplicate names, malformed late records with offsets relative to the complete batch, empty lines, and a fourth record; every failure must preserve all previously committed record fields and order. Include tests proving prior committed contents survive each failure. Use bounded staging and the existing parser; commit only after the full batch passes. Keep the app id, family and source bindings. Return the complete app files.")
seed['architectural_explanation']="The accepted parent parses and atomically commits one bounded record. This extension reuses that parser line-by-line into a fixed three-record staging table, enforces unique record keys, translates parse offsets to input-stream offsets, and replaces the live table only after all records validate. Error cases fail after earlier valid lines to prove whole-batch rollback, not merely per-record rollback."
seed['exact_answer_files']=files
seed['developer_prompt']=seed.pop('developer_prompt')
RawCandidateSeed.model_validate(seed)
row={'base_files':base,'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'parent_candidate_id':parent['candidate_id'],'scenario':'Transactional newline record batch import','seed':seed,'split':'train','task_kind':'feature_extension','transformation_description':'Extend single-record atomic parsing to a bounded newline batch transaction with unique keys, stream-relative diagnostics and all-or-nothing table commit; preserve parent behavior.'}
(out/'train_candidates_revision2.jsonl').write_text(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
print('wrote',len(s), 'schema valid')
