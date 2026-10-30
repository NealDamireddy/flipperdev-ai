#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/str_buffer.h>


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

int32_t b005_train_str_01_app(void* p) {
    UNUSED(p);
    StrBuffer snapshots = {0};
    FuriString* log = furi_string_alloc_set_str("BOOT");
    const char* initial = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%s", "READY");
    const char* ready = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%u", 2U);
    furi_check(strcmp(initial, "BOOT") == 0);
    furi_check(strcmp(ready, "BOOT:READY") == 0);
    furi_check(furi_string_equal_str(log, "BOOT:READY:2"));
    uint32_t crc = crc32_calc_buffer(0U, furi_string_get_cstr(log), furi_string_size(log));
    furi_check(crc != 0U && snapshots.n_owned_strings == 2U);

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

    str_buffer_clear_all_clones(&snapshots);
    furi_string_free(log);
    return 0;
}
