#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/strint.h>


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

furi_string_free(summary); furi_string_free(status); furi_string_free(number); furi_string_free(name); furi_string_free(row);
    return 0;
}
