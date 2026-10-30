import json
from pathlib import Path
ROOT=Path('data/luna_dataset_1800')
registry=json.loads((ROOT/'family_registry.json').read_text())
families={f['family']:f for f in registry['families'] if f['split']=='train'}
manifest={r['source_path']:r for r in map(json.loads,Path('data/corpus/manifest.jsonl').read_text().splitlines())}
OUT=Path(__file__).parents[1]/'train_candidates.jsonl'; SESSION='01a1894c-a0f5-72f0-a65a-ce26afdba55a'
short={'scale_argument_parsing':'args','scale_string_integer':'strint','scale_path_helpers':'path','scale_message_queue':'mq','scale_hex_conversion':'hex','scale_varint_encoding':'var','v2_furi_string_builder':'str','train_family_furi_mutex_synchronization':'mtx'}
counts={k:0 for k in short}; rows=[]
def add(fam,scenario,prompt,why,code,extra=()):
 counts[fam]+=1; cid=f'b006_train_{short[fam]}_{counts[fam]:02}'
 paths=sorted(set(families[fam]['sources'])|set(extra)); headers=sorted(p for p in paths if p.endswith('.h'))
 includes=['#include <furi.h>']+['#include <'+p+'>' for p in headers if p!='furi/core/base.h']
 c='\n'.join(includes)+'\n\n'+f'int32_t {cid}_app(void* context) {{\n    UNUSED(context);\n{code.strip()}\n    return 0;\n}}\n'
 famfile=f'App(\n    appid="{cid}",\n    name="{cid} Utility Check",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{cid}_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'
 entries=[manifest[p] for p in paths]
 seed={'candidate_id':cid,'bucket':'B' if any(p.startswith('furi/core/') for p in paths) else 'C','task_category':'furi_hal_api_usage','task_family':fam,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':entries[0]['git_commit'],'git_blob_shas':{p:manifest[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:manifest[p]['sha256'] for p in paths},'license':'GPL-3.0','pin_version':entries[0]['pin_version'],'developer_prompt':prompt,'architectural_explanation':why,'exact_answer_files':{'application.fam':famfile,cid+'.c':c},'initial_broken_files':{}}
 rows.append({'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'scenario':scenario})

# Parse a configuration record with two semantically distinct fields and all-or-nothing acceptance.
add('scale_argument_parsing','quoted destination plus CSV readings are validated before preparing a summary','Write an app that parses a quoted CSV destination and signed comma-separated readings, validates the extension, and computes a report only after every field succeeds.','Quoted parsing preserves embedded spaces; path extraction validates the output type. Integer end pointers delimit every field, and report state is only published after complete input consumption.','''    FuriString* args=furi_string_alloc_set_str("\\\"/ext/week 1.csv\\\" 8,-3,15");
    FuriString* path=furi_string_alloc(); FuriString* ext=furi_string_alloc(); FuriString* row=furi_string_alloc(); FuriString* report=furi_string_alloc();
    furi_check(args_read_probably_quoted_string_and_trim(args,path)); path_extract_ext_str(path,ext); furi_check(furi_string_equal_str(ext,".csv"));
    furi_check(args_read_string_and_trim(args,row) && furi_string_empty(args));
    const char* p=furi_string_get_cstr(row); int32_t sum=0; size_t n=0U;
    while(*p){char* end=NULL; int32_t v=0; furi_check(strint_to_int32(p,&end,&v,10U)==StrintParseNoError); furi_check(end>p && (*end==',' || *end=='\\0')); sum+=v; n++; p=(*end==',')?end+1:end;}
    furi_string_printf(report,"%zu:%ld",n,(long)sum); furi_check(furi_string_equal_str(report,"3:20"));
    furi_string_free(report); furi_string_free(row); furi_string_free(ext); furi_string_free(path); furi_string_free(args);''',['furi/core/string.h','furi/core/string.c','lib/toolbox/args.h','lib/toolbox/args.c','lib/toolbox/path.h','lib/toolbox/path.c','lib/toolbox/strint.h','lib/toolbox/strint.c'])
add('scale_argument_parsing','valid command grammar still rejects an unsupported operation','Build a command dispatcher that parses a command and integer argument, accepting only READ or STATUS while proving ERASE is rejected before its value is acted on.','Syntactic validity and semantic dispatch are separate. The first token is consumed, unsupported commands are rejected, and the remaining numeric token is not treated as a known operation.','''    FuriString* args=furi_string_alloc_set_str("ERASE 12"); FuriString* op=furi_string_alloc();
    furi_check(args_read_string_and_trim(args,op));
    bool accepted=furi_string_equal_str(op,"READ") || furi_string_equal_str(op,"STATUS");
    furi_check(!accepted && !furi_string_empty(args)); furi_string_free(op); furi_string_free(args);''',['furi/core/string.h','furi/core/string.c','lib/toolbox/args.h','lib/toolbox/args.c'])
add('scale_argument_parsing','declared byte count guards exact payload width before hex decoding','Create an app that parses WRITE, a declared byte count, and one hex token; verify exact byte width and reject trailing fields before using decoded values.','The declared byte count is parsed as an integer and converted to an exact hex-character width before calling the destination-size-unaware decoder. The short-token branch is rejected without invoking the decoder, preventing an undersized payload from being misread as a complete record.','''FuriString* args=furi_string_alloc_set_str("WRITE 03 A10F22"); FuriString* w=furi_string_alloc(); uint8_t b[3]={0U};
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"WRITE"));
    int byte_count=0;
    furi_check(args_read_int_and_trim(args,&byte_count) && byte_count==3);
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args));
    size_t expected_width=(size_t)byte_count*2U;
    bool exact_width=furi_string_size(w)==expected_width;
    if(exact_width) furi_check(hex_chars_to_uint8(furi_string_get_cstr(w),b));
    furi_check(exact_width && b[0]==0xA1U && b[1]==0x0FU && b[2]==0x22U);
    FuriString* short_payload=furi_string_alloc_set_str("A10F");
    bool short_accepted=false;
    if(furi_string_size(short_payload)==expected_width) short_accepted=hex_chars_to_uint8(furi_string_get_cstr(short_payload),b);
    furi_check(!short_accepted);
    furi_string_free(short_payload);
    furi_string_free(w); furi_string_free(args);''',['furi/core/string.h','furi/core/string.c','lib/toolbox/hex.h','lib/toolbox/hex.c'])

# Integer records: distinct output contracts and numeric identity behavior.
add('scale_string_integer','delimited measurements calculate extrema and integer mean','Write an app that scans a signed measurement row and computes min, max, sum, count, and integer mean after validating the whole row.','The parser commits to local accumulators only after each successful conversion and proper delimiter; final assertions make the summary discriminate the input values.','''    const char row[]="12,-4,8"; const char* p=row; int32_t sum=0,min=INT32_MAX,max=INT32_MIN; size_t n=0U;
    while(*p){char* end=NULL; int32_t v=0; furi_check(strint_to_int32(p,&end,&v,10U)==StrintParseNoError); furi_check(end>p && (*end==',' || *end=='\\0')); if(v<min)min=v; if(v>max)max=v; sum+=v; n++; p=(*end==',')?end+1:end;}
    furi_check(n==3U && min==-4 && max==12 && sum==16 && sum/(int32_t)n==5);''')
add('scale_string_integer','colon record parses sequence and signed payload with exact terminal consumption','Create an app parsing a sequence:value record; require the first conversion to stop on the colon and the second to end at the string terminator.','The end pointer is used to enforce grammar boundaries, so additional suffix text is not silently accepted as part of the numeric payload.','''    const char input[]="2048:-17"; char* end=NULL; uint32_t seq=0U; int32_t v=0;
    furi_check(strint_to_uint32(input,&end,&seq,10U)==StrintParseNoError && *end==':' && seq==2048U);
    char* tail=NULL; furi_check(strint_to_int32(end+1,&tail,&v,10U)==StrintParseNoError && *tail=='\\0' && v==-17);''')
add('scale_string_integer','base-zero aliases collide during numeric ID uniqueness validation','Build an app that parses three base-zero IDs and rejects a duplicate by numeric value, even when the repeated value uses a different textual radix spelling.','Values are compared after base autodetection, so `0x10` and octal `020` are equal despite distinct source spellings.','''    const char text[]="0x10,020,16"; const char* p=text; uint32_t ids[3]={0U}; size_t n=0U; bool unique=true;
    while(*p){char* end=NULL; uint32_t x=0U; furi_check(strint_to_uint32(p,&end,&x,0U)==StrintParseNoError && end>p); for(size_t i=0;i<n;i++) if(ids[i]==x) unique=false; furi_check(n<3U); ids[n++]=x; p=(*end==',')?end+1:end;}
    furi_check(n==3U && !unique);''')

# Path composition: route and derive meaningful siblings.
add('scale_path_helpers','nested file is decomposed and a sibling processing artifact is derived','Create an app that extracts a nested file’s leaf, extension, and parent directory, then constructs a sibling `.processed` path.','The output uses the extracted parent directory and the basename without extension, preserving hierarchy while changing the artifact suffix.','''    FuriString* p=furi_string_alloc_set_str("/ext/inbox/shift-2.log"); FuriString* leaf=furi_string_alloc(); FuriString* ext=furi_string_alloc(); FuriString* dir=furi_string_alloc(); FuriString* out=furi_string_alloc();
    path_extract_basename(furi_string_get_cstr(p),leaf); path_extract_ext_str(p,ext); path_extract_dirname(furi_string_get_cstr(p),dir);
    furi_check(furi_string_equal_str(leaf,"shift-2.log") && furi_string_equal_str(ext,".log"));
    furi_string_printf(out,"%s/shift-2.processed",furi_string_get_cstr(dir)); furi_check(furi_string_equal_str(out,"/ext/inbox/shift-2.processed"));
    furi_string_free(out); furi_string_free(dir); furi_string_free(ext); furi_string_free(leaf); furi_string_free(p);''',['furi/core/string.h','furi/core/string.c'])
add('scale_path_helpers','directory-only input is rejected while valid file extension is retained','Write an app that checks ASCII path policy and accepts a file with an allowed extension, while rejecting a path ending at a directory separator as a file candidate.','The file path passes ASCII validation and yields `.bin`; extraction from the directory path leaves an empty extension, which triggers rejection.','''    FuriString* file=furi_string_alloc_set_str("/ext/archive/data.bin"); FuriString* dir=furi_string_alloc_set_str("/ext/archive/"); FuriString* ext=furi_string_alloc();
    bool file_ok=path_contains_only_ascii(furi_string_get_cstr(file)); path_extract_ext_str(file,ext); file_ok=file_ok && furi_string_equal_str(ext,".bin");
    path_extract_ext_str(dir,ext); bool dir_ok=!furi_string_empty(ext); furi_check(file_ok && !dir_ok);
    furi_string_free(ext); furi_string_free(dir); furi_string_free(file);''',['furi/core/string.h','furi/core/string.c'])
add('scale_path_helpers','incremental path append feeds later dirname and stem extraction','Create an app that appends category and leaf components to a root, then verifies the final parent and extensionless stem for an index key.','The mutating path builder’s result becomes the input to independent extraction operations; assertions ensure each sees the fully accumulated path.','''    FuriString* p=furi_string_alloc_set_str("/ext/logs"); FuriString* dir=furi_string_alloc(); FuriString* stem=furi_string_alloc();
    path_append(p,"daily"); path_append(p,"run-01.txt"); furi_check(furi_string_equal_str(p,"/ext/logs/daily/run-01.txt"));
    path_extract_dirname(furi_string_get_cstr(p),dir); path_extract_filename_no_ext(furi_string_get_cstr(p),stem);
    furi_check(furi_string_equal_str(dir,"/ext/logs/daily") && furi_string_equal_str(stem,"run-01"));
    furi_string_free(stem); furi_string_free(dir); furi_string_free(p);''',['furi/core/string.h','furi/core/string.c'])

# Queue: typed data flow to accepted output and transaction rollback.
add('scale_message_queue','consumer verifies sequence progression while aggregating typed records','Create an app that queues three typed readings, drains in FIFO order, checks monotonic sequence numbers, and computes a sum from consumed records.','Queue operations provide the ordering; each successful get must match the next expected sequence before its value is accumulated.','''    typedef struct {uint32_t seq; int16_t value;} Rec; FuriMessageQueue* q=furi_message_queue_alloc(3U,sizeof(Rec));
    Rec in[3]={{.seq=4U,.value=10},{.seq=5U,.value=-2},{.seq=6U,.value=7}}, out={0};
    for(size_t i=0;i<3U;i++)furi_check(furi_message_queue_put(q,&in[i],0U)==FuriStatusOk);
    uint32_t want=4U; int sum=0; for(size_t i=0;i<3U;i++){furi_check(furi_message_queue_get(q,&out,0U)==FuriStatusOk);furi_check(out.seq==want++);sum+=out.value;}
    furi_check(sum==15 && furi_message_queue_get_count(q)==0U); furi_message_queue_free(q);''',['furi/core/message_queue.h','furi/core/message_queue.c'])
add('scale_message_queue','staged batch is invisible after third record exceeds queue capacity','Write an app using a two-slot queue as a staging transaction; when the third put fails, reset the queue and assert all-or-nothing visibility.','The API reports the full-queue resource status. Reset discards the two staged records before any consumer can observe a partial batch.','''    typedef struct {uint8_t type; uint16_t value;} Item; FuriMessageQueue* q=furi_message_queue_alloc(2U,sizeof(Item));
    Item a={.type=1U,.value=2U},b={.type=1U,.value=4U},c={.type=1U,.value=8U};
    furi_check(furi_message_queue_put(q,&a,0U)==FuriStatusOk && furi_message_queue_put(q,&b,0U)==FuriStatusOk);
    FuriStatus third=furi_message_queue_put(q,&c,0U); if(third!=FuriStatusOk)furi_check(furi_message_queue_reset(q)==FuriStatusOk);
    furi_check(third==FuriStatusErrorResource && furi_message_queue_get_count(q)==0U && furi_message_queue_get_space(q)==2U); furi_message_queue_free(q);''',['furi/core/message_queue.h','furi/core/message_queue.c'])
add('scale_message_queue','consumer report is finalized only after all queued samples are drained','Build an app that drains queued channel samples into separate channel totals and verifies that the queue is empty before computing the final report.','The consumer aggregates by typed channel after each successful get, then checks empty state and independently validates both subtotals.','''    typedef struct {uint8_t channel; int16_t sample;} Sample; FuriMessageQueue* q=furi_message_queue_alloc(4U,sizeof(Sample));
    Sample a[4]={{.channel=1U,.sample=4},{.channel=2U,.sample=10},{.channel=1U,.sample=7},{.channel=2U,.sample=-2}}, x={0};
    for(size_t i=0;i<4U;i++)furi_check(furi_message_queue_put(q,&a[i],0U)==FuriStatusOk);
    int totals[3]={0}; while(furi_message_queue_get_count(q)){furi_check(furi_message_queue_get(q,&x,0U)==FuriStatusOk);furi_check(x.channel>=1U && x.channel<=2U);totals[x.channel]+=x.sample;}
    furi_check(totals[1]==11 && totals[2]==8 && furi_message_queue_get_count(q)==0U); furi_message_queue_free(q);''',['furi/core/message_queue.h','furi/core/message_queue.c'])

# Hex formats: real multi-field parsing and explicit endianness.
add('scale_hex_conversion','record type and fixed payload fields are dispatched separately','Create an app parsing a record type, two-byte payload, and one-byte trailer; dispatch only the supported type and preserve field boundaries.','The type token controls the supported path; payload and trailer use separate fixed buffers, preventing the trailer from being accidentally included in payload conversion.','''    FuriString* args=furi_string_alloc_set_str("D1 1020 7A"); FuriString* w=furi_string_alloc(); uint8_t payload[2]={0U},tail[1]={0U};
    furi_check(args_read_string_and_trim(args,w) && furi_string_equal_str(w,"D1"));
    furi_check(args_read_string_and_trim(args,w) && hex_chars_to_uint8(furi_string_get_cstr(w),payload));
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args) && hex_chars_to_uint8(furi_string_get_cstr(w),tail));
    furi_check(payload[0]==0x10U && payload[1]==0x20U && tail[0]==0x7AU); furi_string_free(w); furi_string_free(args);''',['furi/core/string.h','furi/core/string.c','lib/toolbox/args.h','lib/toolbox/args.c'])
add('scale_hex_conversion','wire header bytes decode into fields with distinct endian contracts','Write an app decoding four hex bytes into a big-endian payload length and little-endian tag, checking the field values independently.','Byte text is converted first; explicit shifts and index order implement each field’s stated wire order.','''    uint8_t b[4]={0U}; furi_check(hex_chars_to_uint8("01203412",b));
    uint16_t length=(uint16_t)(((uint16_t)b[0]<<8)|b[1]); uint16_t tag=(uint16_t)(((uint16_t)b[3]<<8)|b[2]);
    furi_check(length==0x0120U && tag==0x1234U);''')
add('scale_hex_conversion','later malformed field rejects record without corrupting first decoded field','Build an app parsing two hex fields and reject the complete record if the second token contains a non-hex nibble, while retaining the already decoded first field.','Each conversion writes to a separate initialized destination. A failed second parse leaves record acceptance false; the first decoded byte remains independently checkable.','''    FuriString* args=furi_string_alloc_set_str("AA 1G"); FuriString* w=furi_string_alloc(); uint8_t first[1]={0U},second[1]={0U}; bool accepted=false;
    furi_check(args_read_string_and_trim(args,w) && hex_chars_to_uint8(furi_string_get_cstr(w),first) && first[0]==0xAAU);
    furi_check(args_read_string_and_trim(args,w) && furi_string_empty(args)); accepted=hex_chars_to_uint8(furi_string_get_cstr(w),second);
    furi_check(!accepted && first[0]==0xAAU); furi_string_free(w); furi_string_free(args);''',['furi/core/string.h','furi/core/string.c','lib/toolbox/args.h','lib/toolbox/args.c'])

# Stream records: length-delimited decode and saved cursor semantics.
add('scale_varint_encoding','count-prefixed signed record consumes exactly its declared item count','Create an app encoding two signed measurements after an unsigned count prefix, then decode exactly the count and assert the cursor ends at the record boundary.','The count determines decode iterations, while every unpack return size advances a bounded cursor. The final cursor equality detects extra or unconsumed bytes.','''    uint8_t data[16]={0U}; size_t n=varint_uint32_pack(2U,data); n+=varint_int32_pack(-9,data+n); n+=varint_int32_pack(40,data+n);
    uint32_t count=0U; size_t cur=varint_uint32_unpack(&count,data,n); furi_check(count==2U); int32_t got[2]={0};
    for(uint32_t i=0;i<count;i++){size_t used=varint_int32_unpack(&got[i],data+cur,n-cur);furi_check(used>0U);cur+=used;}
    furi_check(got[0]==-9 && got[1]==40 && cur==n);''')
add('scale_varint_encoding','adjacent length-prefixed frames preserve independent payload boundaries','Write an app serializing two unsigned varints as separate length-prefixed frames, then decode each payload using its frame length and require complete stream consumption.','Each prefix describes one encoded payload’s byte length. Advancing by header and payload extent prevents the next frame from being parsed at the wrong offset.','''    uint8_t stream[16]={0U}; size_t n=0U; const uint32_t values[2]={127U,300U};
    for(size_t i=0;i<2U;i++){uint8_t p[5]={0U};size_t z=varint_uint32_pack(values[i],p);n+=varint_uint32_pack((uint32_t)z,stream+n);memcpy(stream+n,p,z);n+=z;}
    size_t cur=0U; for(size_t i=0;i<2U;i++){uint32_t len=0U;size_t h=varint_uint32_unpack(&len,stream+cur,n-cur);cur+=h;furi_check(len>0U && len<=n-cur);uint32_t v=0U;size_t used=varint_uint32_unpack(&v,stream+cur,len);furi_check(used==len && v==values[i]);cur+=len;} furi_check(cur==n);''')
add('scale_varint_encoding','incomplete final continuation leaves persistent cursor at field start','Create a stream reader that consumes one complete varint and then defers an incomplete continuation byte without advancing the persistent cursor into that field.','The first decoder result advances by two bytes. The remaining suffix is checked for a terminating byte before decode; absence preserves the cursor at offset two.','''    const uint8_t wire[]={0xACU,0x02U,0x80U}; size_t cur=0U; uint32_t v=0U;
    size_t used=varint_uint32_unpack(&v,wire+cur,sizeof(wire)-cur); furi_check(v==300U && used==2U); cur+=used; size_t start=cur;
    bool complete=false; for(size_t i=cur;i<sizeof(wire);i++) if((wire[i]&0x80U)==0U) complete=true;
    if(complete)cur+=varint_uint32_unpack(&v,wire+cur,sizeof(wire)-cur);
    furi_check(!complete && cur==start && cur==2U);''')

# FuriString report construction targets real parse-to-output dataflow.
add('v2_furi_string_builder','parsed semicolon row becomes a canonical key-value report','Write an app parsing a three-field semicolon row, validate the numeric field and status token, and format a canonical key-value summary.','The row is sliced at known delimiters into independent strings; integer parsing is constrained to the middle field, and output is formatted from parsed values.','''    FuriString* row=furi_string_alloc_set_str("TEMP;42;OK"); FuriString* key=furi_string_alloc(); FuriString* num=furi_string_alloc(); FuriString* status=furi_string_alloc(); FuriString* out=furi_string_alloc();
    furi_string_set_n(key,row,0U,4U); furi_string_set_n(num,row,5U,2U); furi_string_set_n(status,row,8U,2U);
    int32_t value=0; char* end=NULL; furi_check(strint_to_int32(furi_string_get_cstr(num),&end,&value,10U)==StrintParseNoError && *end=='\\0' && value==42);
    furi_check(furi_string_equal_str(status,"OK")); furi_string_printf(out,"%s=%ld;%s",furi_string_get_cstr(key),(long)value,furi_string_get_cstr(status));
    furi_check(furi_string_equal_str(out,"TEMP=42;OK")); furi_string_free(out);furi_string_free(status);furi_string_free(num);furi_string_free(key);furi_string_free(row);''',['lib/toolbox/strint.h','lib/toolbox/strint.c'])
add('v2_furi_string_builder','format report from distinct parsed columns without mutating original input','Build an app that copies a delimited row, replaces one field in the working copy, and checks the source record remains unchanged while the formatted output reflects the edit.','Copy creates independent mutable storage. Replacement operates on the copy; comparing source and destination verifies intentional non-aliasing and resulting content.','''    FuriString* source=furi_string_alloc_set_str("mode=slow;retry=2"); FuriString* work=furi_string_alloc(); furi_string_set(work,source);
    furi_string_replace_at(work,5U,4U,"fast");
    furi_check(furi_string_equal_str(source,"mode=slow;retry=2")); furi_check(furi_string_equal_str(work,"mode=fast;retry=2"));
    furi_string_free(work); furi_string_free(source);''',['lib/toolbox/strint.h','lib/toolbox/strint.c'])
add('v2_furi_string_builder','multi-line summary uses formatted values and exact append order','Create an app that builds a two-line diagnostic report from a parsed error code and message, then verifies ordering and final byte length.','Formatting appends a complete first line before the second; the final string comparison and size assertion discriminate ordering and newline placement.','''    FuriString* report=furi_string_alloc(); FuriString* code=furi_string_alloc_set_str("17"); FuriString* message=furi_string_alloc_set_str("timeout");
    int32_t n=0; char* end=NULL; furi_check(strint_to_int32(furi_string_get_cstr(code),&end,&n,10U)==StrintParseNoError && *end=='\\0');
    furi_string_printf(report,"ERR %ld\\n%s",(long)n,furi_string_get_cstr(message));
    furi_check(furi_string_equal_str(report,"ERR 17\\ntimeout") && furi_string_size(report)==14U);
    furi_string_free(message);furi_string_free(code);furi_string_free(report);''',['lib/toolbox/strint.h','lib/toolbox/strint.c'])

# Mutex scenarios were intentionally omitted: prior batch exhausts useful single-thread API assertions.



def validate_hex_width_guard(code):
    """Declared-width FuriString payloads must be guarded before hex decode."""
    call = 'hex_chars_to_uint8(furi_string_get_cstr(w),b)'
    if call not in code or 'byte_count' not in code:
        return True
    guard = 'bool exact_width=furi_string_size(w)==expected_width;'
    branch = 'if(exact_width) furi_check(' + call + ')'
    return guard in code and branch in code and code.index(guard) < code.index(branch)

for row in rows:
    seed=row['seed']
    c=seed['exact_answer_files'][seed['candidate_id']+'.c']
    if not validate_hex_width_guard(c):
        raise RuntimeError('missing payload width guard in '+seed['candidate_id'])

if len(rows)!=21: raise RuntimeError(f'Expected21 got{len(rows)}')
OUT.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows)); print('wrote',len(rows),counts)
