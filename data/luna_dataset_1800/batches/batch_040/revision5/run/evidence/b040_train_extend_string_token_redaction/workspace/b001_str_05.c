#include <furi.h>
#include <furi/core/string.h>
#include <string.h>


static bool redact_token_fields(const FuriString* input,FuriString* output){
    char raw[64],result[128];size_t n=furi_string_size(input);if(n==0U||n>=sizeof(raw))return false;memcpy(raw,furi_string_get_cstr(input),n);raw[n]='\0';if(raw[n-1U]==';')return false;
    size_t pos=0U,out=0U;
    while(pos<n){
        size_t end=pos;while(end<n&&raw[end]!=';')end++;size_t eq=pos;while(eq<end&&raw[eq]!='=')eq++;
        if(eq==end||eq==pos){return false;}
        size_t key_len=eq-pos;
        size_t value_start=eq+1U,value_len=end-value_start;bool secret=key_len==5U&&memcmp(raw+pos,"token",5U)==0;
        size_t prefix=key_len+1U,replacement=secret?3U:value_len,delimiter=end<n?1U:0U;
        if(out+prefix+replacement+delimiter>=sizeof(result))return false;
        memcpy(result+out,raw+pos,prefix);out+=prefix;
        if(secret){memcpy(result+out,"***",3U);out+=3U;}else{memcpy(result+out,raw+value_start,value_len);out+=value_len;}
        if(delimiter){result[out++]=';';}
        pos=end+1U;
    }
    result[out]='\0';furi_string_set_str(output,result);return true;
}

int32_t b001_str_05_app(void* p) {
    UNUSED(p);
    FuriString* s = furi_string_alloc_set_str("red,red,blue");
    furi_string_replace_all_str(s, "red", "x");
    furi_check(furi_string_equal_str(s, "x,x,blue"));
    FuriString* profile=furi_string_alloc_set_str("name=lab;not_token=shown;token=AB12;mode=read;token=CD34;token=");
    FuriString* redacted=furi_string_alloc_set_str("prior");
    furi_check(redact_token_fields(profile,redacted));
    furi_check(furi_string_equal_str(redacted,"name=lab;not_token=shown;token=***;mode=read;token=***;token=***"));
    furi_string_set_str(profile,"name=lab;token");
    furi_check(!redact_token_fields(profile,redacted));furi_check(furi_string_equal_str(redacted,"name=lab;not_token=shown;token=***;mode=read;token=***;token=***"));
    char oversized[65];memset(oversized,'x',64U);oversized[64]='\0';furi_string_set_str(profile,oversized);
    furi_check(!redact_token_fields(profile,redacted));furi_check(furi_string_equal_str(redacted,"name=lab;not_token=shown;token=***;mode=read;token=***;token=***"));
    furi_string_set_str(profile,"name=lab;token=AB12;");furi_check(!redact_token_fields(profile,redacted));furi_check(furi_string_equal_str(redacted,"name=lab;not_token=shown;token=***;mode=read;token=***;token=***"));
    furi_string_set_str(profile,"");furi_check(!redact_token_fields(profile,redacted));furi_check(furi_string_equal_str(redacted,"name=lab;not_token=shown;token=***;mode=read;token=***;token=***"));
    furi_string_free(redacted);furi_string_free(profile);furi_string_free(s);
    return 0;
}
