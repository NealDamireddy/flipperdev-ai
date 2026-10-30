#include <furi.h>
#include <lib/toolbox/args.h>
#include <string.h>


typedef struct { char label[24]; uint8_t limit; } ProfileOptions;
static bool parse_profile_options(FuriString* input,ProfileOptions* output){
    FuriString* args=furi_string_alloc();FuriString* option=furi_string_alloc();FuriString* value=furi_string_alloc();furi_string_set(args,input);
    ProfileOptions next=*output;bool have_label=false,have_limit=false,ok=true;
    while(!furi_string_empty(args)){
        if(!args_read_string_and_trim(args,option)){ok=false;break;}
        if(furi_string_equal_str(option,"--label")){
            if(have_label||!args_read_probably_quoted_string_and_trim(args,value)){ok=false;break;}
            size_t n=furi_string_size(value);if(n==0U||n>=sizeof(next.label)){ok=false;break;}
            memcpy(next.label,furi_string_get_cstr(value),n);next.label[n]='\0';have_label=true;
        }else if(furi_string_equal_str(option,"--limit")){
            if(have_limit||!args_read_string_and_trim(args,value)){ok=false;break;}
            const char* p=furi_string_get_cstr(value);if(*p=='\0'){ok=false;break;}uint32_t number=0U;
            for(;*p;p++){if(*p<'0'||*p>'9'){ok=false;break;}uint32_t digit=(uint32_t)(*p-'0');if(number>(60U-digit)/10U){ok=false;break;}number=number*10U+digit;}
            if(!ok||number==0U){ok=false;break;}next.limit=(uint8_t)number;have_limit=true;
        }else{ok=false;break;}
    }
    if(!have_label||!have_limit){ok=false;}
    if(ok){*output=next;}
    furi_string_free(value);furi_string_free(option);furi_string_free(args);return ok;
}

int32_t b002_train_args_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("\"two words\"  tail");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_probably_quoted_string_and_trim(args, word));
    furi_check(furi_string_equal_str(word, "two words"));
    furi_check(furi_string_equal_str(args, "tail"));
    ProfileOptions options={.label="old",.limit=5U};FuriString* command=furi_string_alloc_set_str("--label \"North Bay\" --limit 12");
    furi_check(parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label Solo --limit 8 --limit 9");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--unknown x --label New --limit 4");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label New --limit 61");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label \"broken --limit 3");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label New --limit +2");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label New --limit 0");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_set_str(command,"--label 123456789012345678901234 --limit 3");furi_check(!parse_profile_options(command,&options));furi_check(strcmp(options.label,"North Bay")==0&&options.limit==12U);
    furi_string_free(command);furi_string_free(word); furi_string_free(args);
    return 0;
}
