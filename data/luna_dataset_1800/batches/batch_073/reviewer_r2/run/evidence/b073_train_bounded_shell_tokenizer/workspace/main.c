#include <furi.h>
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
