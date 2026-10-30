import json,sys
from pathlib import Path
sys.path.insert(0,'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
root=Path.cwd();data=root/'data/luna_dataset_1800';out=data/'batches/batch_073';d=json.load(open(data/'progress.json'));rows=[json.loads(x) for x in open(data/d['export']/'train.jsonl')];parents={x['candidate_id']:x for x in rows}
def provenance(parent_id):
 p=parents[parent_id]
 return {k:p[k] for k in ('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')}
def newrow(cid,family_parent,scenario,prompt,explanation,fam,csource):
 meta=provenance(family_parent); meta.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':explanation,'exact_answer_files':{'application.fam':fam,'main.c':csource},'initial_broken_files':{}})
 RawCandidateSeed.model_validate(meta)
 return {'seed':meta,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'scenario':scenario}

tok_fam='''App(\n    appid="b073_shell_tokenizer",\n    name="Bounded Shell Tokenizer",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_shell_tokenizer_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
tok_c=r'''#include <furi.h>
#include <furi/core/string.h>
#include <string.h>

static bool tokenize_command(const FuriString* input,char output[4][24],size_t* output_count) {
    if(!input || !output || !output_count) { return false; }
    char staged[4][24]={{0}};
    size_t count=0U;
    size_t used=0U;
    char quote='\0';
    bool started=false;
    size_t length=furi_string_size(input);
    for(size_t i=0U;i<length;i++) {
        char ch=furi_string_get_char(input,i);
        if(ch=='\\') {
            if(i+1U>=length) { return false; }
            ch=furi_string_get_char(input,++i);
            started=true;
        } else if(quote!='\0') {
            if(ch==quote) { quote='\0'; continue; }
            started=true;
        } else if(ch=='\'' || ch=='"') {
            quote=ch;
            started=true;
            continue;
        } else if(ch==' ' || ch=='\t') {
            if(started) {
                if(count>=4U) { return false; }
                staged[count++][used]='\0';
                used=0U;
                started=false;
            }
            continue;
        } else {
            started=true;
        }
        if(count>=4U || used>=23U) { return false; }
        staged[count][used++]=ch;
    }
    if(quote!='\0') { return false; }
    if(started) {
        if(count>=4U) { return false; }
        staged[count++][used]='\0';
    }
    if(count==0U) { return false; }
    memcpy(output,staged,sizeof(staged));
    *output_count=count;
    return true;
}

int32_t b073_shell_tokenizer_app(void* p) {
    UNUSED(p);
    FuriString* command=furi_string_alloc_set_str("open \"log file.txt\" 'tag it'");
    char tokens[4][24]={{0}};
    size_t count=0U;
    furi_check(tokenize_command(command,tokens,&count));
    furi_check(count==3U && strcmp(tokens[0],"open")==0 && strcmp(tokens[1],"log file.txt")==0 && strcmp(tokens[2],"tag it")==0);
    furi_string_set_str(command,"say one\\ two");
    furi_check(tokenize_command(command,tokens,&count));
    furi_check(count==2U && strcmp(tokens[0],"say")==0 && strcmp(tokens[1],"one two")==0);
    char prior[4][24];
    memcpy(prior,tokens,sizeof(prior));
    size_t prior_count=count;
    const char* malformed[]={"open \"unfinished","open trailing\\","one two three four five","123456789012345678901234"};
    for(size_t i=0U;i<sizeof(malformed)/sizeof(malformed[0]);i++) {
        furi_string_set_str(command,malformed[i]);
        furi_check(!tokenize_command(command,tokens,&count));
        furi_check(count==prior_count && memcmp(tokens,prior,sizeof(prior))==0);
    }
    furi_string_free(command);
    return 0;
}
'''
rows_out=[]
rows_out.append(newrow('b073_train_bounded_shell_tokenizer','b026_train_str_01','Quoted and escaped command tokenization','''Create a complete external app with a bounded shell-style command tokenizer for an on-device diagnostic command. Split on spaces/tabs outside quotes; remove matching single or double quote delimiters; let backslash escape the next byte inside or outside quotes; preserve empty quoted arguments. Support at most four tokens of at most 23 bytes each. Reject unmatched quotes, trailing backslash, excess tokens, and overlong token without changing the caller's prior token array/count. Verify `open "log file.txt" 'tag it'` and `say one\\ two`, then assert each malformed case preserves the previous successful token result. Do not execute commands or claim shell compatibility beyond this grammar.''','The tokenizer is a bounded input grammar for an embedded command console. It stages every token locally and publishes the array/count only after quote, escape, token-count and token-size validation succeeds.','''App(\n    appid="b073_shell_tokenizer",\n    name="Bounded Shell Tokenizer",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_shell_tokenizer_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',tok_c))

expr_fam='''App(\n    appid="b073_expression_eval",\n    name="Bounded Expression Evaluator",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_expression_eval_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
expr_c=r'''#include <furi.h>
#include <lib/toolbox/strint.h>
#include <stdint.h>
#include <limits.h>
#include <string.h>

typedef struct { const char* text; size_t position; size_t length; uint8_t depth; } ExprParser;
static void skip_spaces(ExprParser* parser) {
    while(parser->position<parser->length && (parser->text[parser->position]==' ' || parser->text[parser->position]=='\t')) { parser->position++; }
}
static bool parse_expression(ExprParser* parser,int32_t* value);
static bool parse_factor(ExprParser* parser,int32_t* value) {
    skip_spaces(parser);
    if(parser->position>=parser->length) { return false; }
    if(parser->text[parser->position]=='(') {
        if(parser->depth>=8U) { return false; }
        parser->position++;
        parser->depth++;
        bool ok=parse_expression(parser,value);
        parser->depth--;
        skip_spaces(parser);
        if(!ok || parser->position>=parser->length || parser->text[parser->position]!=')') { return false; }
        parser->position++;
        return true;
    }
    size_t start=parser->position;
    while(parser->position<parser->length && parser->text[parser->position]>='0' && parser->text[parser->position]<='9') { parser->position++; }
    if(parser->position==start) { return false; }
    size_t token_len=parser->position-start;
    if(token_len>=12U) { return false; }
    char token[12];
    memcpy(token,parser->text+start,token_len);
    token[token_len]='\0';
    char* end=NULL;
    int32_t parsed=0;
    if(strint_to_int32(token,&end,&parsed,10U)!=StrintParseNoError || !end || *end!='\0') { return false; }
    *value=parsed;
    return true;
}
static bool checked_result(int64_t result,int32_t* value) {
    if(result<INT32_MIN || result>INT32_MAX) { return false; }
    *value=(int32_t)result;
    return true;
}
static bool parse_term(ExprParser* parser,int32_t* value) {
    if(!parse_factor(parser,value)) { return false; }
    for(;;) {
        skip_spaces(parser);
        if(parser->position>=parser->length || (parser->text[parser->position]!='*' && parser->text[parser->position]!='/')) { return true; }
        char op=parser->text[parser->position++];
        int32_t right=0;
        if(!parse_factor(parser,&right)) { return false; }
        if(op=='/' && right==0) { return false; }
        int64_t result=(op=='*')?((int64_t)*value*(int64_t)right):((int64_t)*value/(int64_t)right);
        if(!checked_result(result,value)) { return false; }
    }
}
static bool parse_expression(ExprParser* parser,int32_t* value) {
    if(!parse_term(parser,value)) { return false; }
    for(;;) {
        skip_spaces(parser);
        if(parser->position>=parser->length || (parser->text[parser->position]!='+' && parser->text[parser->position]!='-')) { return true; }
        char op=parser->text[parser->position++];
        int32_t right=0;
        if(!parse_term(parser,&right)) { return false; }
        int64_t result=(op=='+')?((int64_t)*value+(int64_t)right):((int64_t)*value-(int64_t)right);
        if(!checked_result(result,value)) { return false; }
    }
}
static bool evaluate_expression(const char* text,int32_t* output) {
    if(!text || !output) { return false; }
    size_t length=strlen(text);
    if(length==0U || length>64U) { return false; }
    ExprParser parser={.text=text,.position=0U,.length=length,.depth=0U};
    int32_t staged=0;
    if(!parse_expression(&parser,&staged)) { return false; }
    skip_spaces(&parser);
    if(parser.position!=parser.length) { return false; }
    *output=staged;
    return true;
}
int32_t b073_expression_eval_app(void* p) {
    UNUSED(p);
    int32_t value=-777;
    furi_check(evaluate_expression("2 + 3 * 4",&value) && value==14);
    furi_check(evaluate_expression("(20-8)/3",&value) && value==4);
    furi_check(evaluate_expression("1-9/2",&value) && value==-3);
    const char* invalid[]={"1+","7/(3-3)","2147483647+1","2**3","(1+2","1+2)","999999999999"};
    for(size_t i=0U;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        value=12345;
        furi_check(!evaluate_expression(invalid[i],&value));
        furi_check(value==12345);
    }
    return 0;
}
'''
rows_out.append(newrow('b073_train_bounded_expression_evaluator','b022_train_strint_02','Bounded integer expression evaluator','''Create a complete external app evaluating bounded decimal integer expressions with precedence and parentheses. Support nonnegative decimal literals, parentheses, unary-free `+`, `-`, `*`, and `/`; division truncates toward zero. Ignore spaces/tabs. Limit input to 64 bytes and nesting to eight. Use the pinned strint API for literal conversion, require full numeric token consumption, and reject malformed syntax, division by zero, and any intermediate signed 32-bit overflow without changing the previous result. Verify `2 + 3 * 4` is 14, `(20-8)/3` is 4, and `1-9/2` is -3. Include malformed, overflow, and divide-by-zero rollback checks.''','This bounded recursive-descent evaluator applies multiplication/division before addition/subtraction, tracks parenthesis depth, and checks every intermediate result in int64 before narrowing. Literal conversion uses pinned strint after lexical digit scanning; publication occurs only after full-input consumption.','''App(\n    appid="b073_expression_eval",\n    name="Bounded Expression Evaluator",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_expression_eval_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',expr_c))

hist_fam='''App(\n    appid="b073_owned_history",\n    name="Owned Record Undo History",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_owned_history_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
hist_c=r'''#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>

typedef struct { FuriString* key; int32_t value; } HistoryState;
typedef struct { SimpleArray* states; uint32_t count; uint32_t cursor; } History;
static void history_state_init(SimpleArrayElement* element) {
    HistoryState* state=(HistoryState*)element;
    state->key=furi_string_alloc();
    state->value=0;
}
static void history_state_reset(SimpleArrayElement* element) {
    HistoryState* state=(HistoryState*)element;
    furi_string_free(state->key);
    state->key=NULL;
    state->value=0;
}
static void history_state_copy(SimpleArrayElement* element,const SimpleArrayElement* other) {
    HistoryState* destination=(HistoryState*)element;
    const HistoryState* source=(const HistoryState*)other;
    furi_string_set(destination->key,source->key);
    destination->value=source->value;
}
static const SimpleArrayConfig history_config={.init=history_state_init,.reset=history_state_reset,.copy=history_state_copy,.type_size=sizeof(HistoryState)};
static bool history_commit(History* history,const char* key,int32_t value) {
    if(!history || !key || history->cursor+1U>=simple_array_get_count(history->states)) { return false; }
    uint32_t next=history->cursor+1U;
    HistoryState* state=(HistoryState*)simple_array_get(history->states,next);
    furi_string_set_str(state->key,key);
    state->value=value;
    history->cursor=next;
    history->count=next+1U;
    return true;
}
static bool history_undo(History* history) {
    if(!history || history->cursor==0U) { return false; }
    history->cursor--;
    return true;
}
static bool history_redo(History* history) {
    if(!history || history->cursor+1U>=history->count) { return false; }
    history->cursor++;
    return true;
}
static const HistoryState* history_current(const History* history) {
    if(!history || history->cursor>=history->count) { return NULL; }
    return (const HistoryState*)simple_array_cget(history->states,history->cursor);
}
int32_t b073_owned_history_app(void* p) {
    UNUSED(p);
    History history={.states=simple_array_alloc(&history_config),.count=1U,.cursor=0U};
    simple_array_init(history.states,4U);
    HistoryState* initial=(HistoryState*)simple_array_get(history.states,0U);
    furi_string_set_str(initial->key,"mode");
    initial->value=1;
    furi_check(history_commit(&history,"mode",2));
    furi_check(history_commit(&history,"mode",3));
    furi_check(history_undo(&history) && history_current(&history)->value==2);
    furi_check(history_undo(&history) && history_current(&history)->value==1);
    furi_check(!history_undo(&history));
    furi_check(history_redo(&history) && history_current(&history)->value==2);
    furi_check(history_commit(&history,"mode",9));
    furi_check(history_current(&history)->value==9 && !history_redo(&history));
    furi_check(history_undo(&history) && history_current(&history)->value==2);
    furi_check(history_redo(&history) && history_current(&history)->value==9);
    furi_check(furi_string_equal_str(history_current(&history)->key,"mode"));
    simple_array_free(history.states);
    return 0;
}
'''
rows_out.append(newrow('b073_train_owned_simple_array_undo_redo','b024_train_array_02','Bounded owned-record undo and redo history','''Create a complete app implementing a four-snapshot undo/redo history in SimpleArray with FuriString-owned setting keys. Initialize `mode=1`, commit values 2 and 3, undo twice, redo once, then commit 9 from the earlier cursor. The new commit must discard the old redo state 3; redo must then fail, while undo/redo returns between 2 and 9. Reject undo at the first snapshot and reject commits past capacity without changing the current state. Use the public fixed-capacity SimpleArray API and init/reset/copy callbacks; keep callback-owned strings alive for each slot and free the array once.''','Each slot is a complete owned setting snapshot in a fixed SimpleArray. The cursor/count model supports undo, redo, and branch replacement: committing after undo overwrites the next redo snapshot and shortens the active history. The custom callbacks keep FuriString ownership balanced through array initialization and teardown.','''App(\n    appid="b073_owned_history",\n    name="Owned Record Undo History",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_owned_history_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',hist_c))

# Rate limiter using three fixed owned SimpleArray key states, fully staged before commit.
rate_fam='''App(\n    appid="b073_rate_limit_aggregation",\n    name="Rate Limited Event Summary",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_rate_limit_aggregation_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
rate_c=r'''#include <furi.h>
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
    RateStage staged[3]={{0}};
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
    RateSummary next_summary={0};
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
    RateSummary summary={0};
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
    simple_array_free(states);
    return 0;
}
'''
rows_out.append(newrow('b073_train_rate_limited_event_aggregation','b024_train_array_02','Per-key event rate limiter with transactional summary','''Create a complete app that aggregates an ordered batch of at most eight diagnostic events into a fixed three-key rate-limit table stored in SimpleArray. Each event has a nondecreasing timestamp, key, and severity (info=0, warning=1, error=2). Emit the first event for a key and each later event at least 10 seconds after that key's last emitted event; suppress events inside the window. Preserve per-key last-emitted time and emitted/suppressed counts, plus per-severity batch totals. For the supplied six events, verify radio emits at t=0,10,21 and suppresses t=4,15; battery emits at t=11. Reject out-of-order time, invalid severity, empty/overlong keys, or a fourth key atomically without changing existing table or summary. Use owned FuriString keys with SimpleArray init/reset callbacks and proper teardown.''','Each batch is validated and applied to stack staging records first. Per-key rate state uses owned FuriString labels in a fixed-capacity SimpleArray; the live slots and severity summary update only after all timestamps, keys, severity values, and capacity constraints pass.','''App(\n    appid="b073_rate_limit_aggregation",\n    name="Rate Limited Event Summary",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="b073_rate_limit_aggregation_app",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''',rate_c))

(out/'train_candidates.jsonl').write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in rows_out))
print('schema-valid rows',len(rows_out))
