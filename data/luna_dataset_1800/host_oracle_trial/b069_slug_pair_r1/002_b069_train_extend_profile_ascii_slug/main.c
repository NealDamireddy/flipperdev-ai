#include <furi.h>
#include <furi/core/string.h>

static bool valid_profile_name(const FuriString* candidate) {
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue unicode = 0U;
    size_t count = 0U;
    for(size_t i = 0; i < furi_string_size(candidate); i++) {
        furi_string_utf8_decode(furi_string_get_char(candidate, i), &state, &unicode);
        if(state == FuriStringUTF8StateError) return false;
        if(state == FuriStringUTF8StateStarting) {
            if(unicode < 0x20U || unicode == 0x7FU) return false;
            count++;
            if(count > 12U) return false;
        }
    }
    return state == FuriStringUTF8StateStarting && count > 0U;
}

static bool apply_profile_name(FuriString* stored, const FuriString* candidate) {
    if(!valid_profile_name(candidate)) return false;
    furi_string_set(stored, (FuriString*)candidate);
    return true;
}


static bool profile_name_to_slug(const FuriString* input,FuriString* output) {
    if(!input || !output || !valid_profile_name(input)) { return false; }
    char staged[33];
    size_t used=0U;
    bool pending_separator=false;
    for(size_t i=0U;i<furi_string_size(input);i++) {
        unsigned char ch=(unsigned char)furi_string_get_char(input,i);
        if(ch>=0x80U) { return false; }
        if((ch>='A' && ch<='Z') || (ch>='a' && ch<='z') || (ch>='0' && ch<='9')) {
            if(pending_separator && used>0U) { staged[used++]='-'; }
            pending_separator=false;
            if(used>=sizeof(staged)-1U) { return false; }
            if(ch>='A' && ch<='Z') { ch=(unsigned char)(ch-'A'+'a'); }
            staged[used++]=(char)ch;
        } else if(ch==' ' || ch=='_' || ch=='-') {
            pending_separator=true;
        } else {
            return false;
        }
    }
    if(used==0U) { return false; }
    staged[used]='\0';
    furi_string_set_str(output,staged);
    return true;
}

int32_t b026_train_str_01_app(void* p) {
    UNUSED(p);
    FuriString* stored = furi_string_alloc_set_str("Hall Sensor");
    FuriString* candidate = furi_string_alloc_set_str("Dépôt 1");
    furi_check(apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char tabbed[] = {'R','o','o','m','\t','1','\0'};
    furi_string_set_str(candidate, tabbed);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char incomplete[] = {'X',(char)0xC3,'\0'};
    furi_string_set_str(candidate, incomplete);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));

    FuriString* slug_input=furi_string_alloc_set_str(" H__S -2 ");
    FuriString* slug=furi_string_alloc_set_str("old-slug");
    furi_check(profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"é");
    furi_check(valid_profile_name(slug_input));
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"A/B");
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_set_str(slug_input,"---");
    furi_check(!profile_name_to_slug(slug_input,slug));
    furi_check(furi_string_equal_str(slug,"h-s-2"));
    furi_string_free(slug);
    furi_string_free(slug_input);

    furi_string_free(candidate); furi_string_free(stored);
    return 0;
}
