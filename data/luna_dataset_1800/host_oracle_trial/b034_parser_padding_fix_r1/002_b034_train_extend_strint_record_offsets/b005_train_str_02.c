#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/strint.h>


typedef struct { char name[9]; int32_t reading; char status[9]; } ParsedRecord;
typedef enum { ParseOk, ParseMissingFirstSeparator, ParseEmptyName, ParseNameTooLong,
               ParseMissingSecondSeparator, ParseInvalidNumber, ParseEmptyStatus,
               ParseStatusTooLong, ParseExtraField } ParseCode;
typedef struct { ParseCode code; size_t offset; } ParseError;
static bool parse_record_atomic(const char* text, ParsedRecord* output, ParseError* error) {
    if(!text || !output || !error) return false;
    const size_t length = strlen(text);
    const char* first = strchr(text, ';');
    if(!first) { *error=(ParseError){ParseMissingFirstSeparator,length}; return false; }
    const size_t name_len=(size_t)(first-text);
    if(name_len==0U) { *error=(ParseError){ParseEmptyName,0U}; return false; }
    if(name_len>8U) { *error=(ParseError){ParseNameTooLong,8U}; return false; }
    const char* second=strchr(first+1,';');
    if(!second) { *error=(ParseError){ParseMissingSecondSeparator,length}; return false; }
    const size_t number_len=(size_t)(second-first-1);
    if(number_len==0U || number_len>=16U) { *error=(ParseError){ParseInvalidNumber,(size_t)(first-text)+1U}; return false; }
    char number[16]; memcpy(number,first+1,number_len); number[number_len]='\0';
    int32_t reading=0; char* end=NULL;
    if(strint_to_int32(number,&end,&reading,10U)!=StrintParseNoError || !end || *end!='\0') {
        size_t used=end ? (size_t)(end-number) : 0U;
        *error=(ParseError){ParseInvalidNumber,(size_t)(first-text)+1U+used}; return false;
    }
    const char* status=second+1; const char* extra=strchr(status,';');
    if(extra) { *error=(ParseError){ParseExtraField,(size_t)(extra-text)}; return false; }
    const size_t status_len=strlen(status);
    if(status_len==0U) { *error=(ParseError){ParseEmptyStatus,length}; return false; }
    if(status_len>8U) { *error=(ParseError){ParseStatusTooLong,(size_t)(status-text)+8U}; return false; }
    ParsedRecord staged={0}; memcpy(staged.name,text,name_len); staged.name[name_len]='\0';
    staged.reading=reading; memcpy(staged.status,status,status_len+1U);
    *output=staged; *error=(ParseError){ParseOk,length}; return true;
}
static bool record_is(const ParsedRecord* r,const char* name,int32_t reading,const char* status) {
    return strcmp(r->name,name)==0 && r->reading==reading && strcmp(r->status,status)==0;
}
static void expect_parse_failure(const char* text, ParsedRecord* output, ParseCode code, size_t offset) {
    ParsedRecord before=*output; ParseError error={ParseOk,999U};
    furi_check(!parse_record_atomic(text,output,&error));
    furi_check(error.code==code && error.offset==offset);
    furi_check(strcmp(before.name,output->name)==0);
    furi_check(before.reading==output->reading);
    furi_check(strcmp(before.status,output->status)==0);
}

int32_t b005_train_str_02_app(void* p) {
    UNUSED(p);
    FuriString* row = furi_string_alloc_set_str("TEMP;42;OK");
    size_t first = furi_string_search_char(row, ';', 0U);
    size_t second = furi_string_search_char(row, ';', first + 1U);
    furi_check(first == 4U && second == 7U);
    FuriString* name = furi_string_alloc(); FuriString* number = furi_string_alloc(); FuriString* status = furi_string_alloc();
    furi_string_set_n(name, row, 0U, first);
    furi_string_set_n(number, row, first + 1U, second - first - 1U);
    furi_string_set_n(status, row, second + 1U, furi_string_size(row) - second - 1U);
    int32_t reading = 0; char* end = NULL;
    furi_check(strint_to_int32(furi_string_get_cstr(number), &end, &reading, 10U) == StrintParseNoError);
    furi_check(*end == '\0' && reading == 42 && furi_string_equal_str(status, "OK"));
    FuriString* summary = furi_string_alloc_printf("%s=%ld/%s", furi_string_get_cstr(name), (long)reading, furi_string_get_cstr(status));
    furi_check(furi_string_equal_str(summary, "TEMP=42/OK"));

    ParsedRecord committed={0}; ParseError error={ParseOk,0U};
    furi_check(parse_record_atomic("TEMP;42;OK",&committed,&error));
    furi_check(record_is(&committed,"TEMP",42,"OK") && error.code==ParseOk);
    expect_parse_failure(";42;OK",&committed,ParseEmptyName,0U);
    expect_parse_failure("TEMPERATURE;42;OK",&committed,ParseNameTooLong,8U);
    expect_parse_failure("TEMP;4x;OK",&committed,ParseInvalidNumber,6U);
    expect_parse_failure("TEMP;42",&committed,ParseMissingSecondSeparator,7U);
    expect_parse_failure("TEMP;42;",&committed,ParseEmptyStatus,8U);
    expect_parse_failure("TEMP;42;OK;EXTRA",&committed,ParseExtraField,10U);
    furi_check(record_is(&committed,"TEMP",42,"OK"));
    furi_string_free(summary); furi_string_free(status); furi_string_free(number); furi_string_free(name); furi_string_free(row);
    return 0;
}
