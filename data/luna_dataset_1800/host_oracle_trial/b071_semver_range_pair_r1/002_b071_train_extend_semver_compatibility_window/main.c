#include <furi.h>
#include <lib/toolbox/strint.h>

typedef struct { uint32_t major, minor, patch; } Version;

static bool parse_version(const char* text, Version* out) {
    uint32_t parts[3];
    const char* cursor = text;
    for(size_t i = 0; i < 3U; i++) {
        char* end = NULL;
        if(strint_to_uint32(cursor, &end, &parts[i], 10U) != StrintParseNoError || end == cursor) return false;
        if(i < 2U) { if(*end != '.') return false; cursor = end + 1; }
        else if(*end != '\0') return false;
    }
    *out = (Version){parts[0], parts[1], parts[2]};
    return true;
}

static bool greater(Version a, Version b) {
    if(a.major != b.major) return a.major > b.major;
    if(a.minor != b.minor) return a.minor > b.minor;
    return a.patch > b.patch;
}


static int compare_versions(Version left,Version right) {
    if(left.major!=right.major) { return left.major<right.major?-1:1; }
    if(left.minor!=right.minor) { return left.minor<right.minor?-1:1; }
    if(left.patch!=right.patch) { return left.patch<right.patch?-1:1; }

    bool matches=false;
    furi_check(version_matches_range("2.10.3",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("2.9.0",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("3.0.0",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.8.9",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.10.3",">2.10.3,<=2.10.4",&matches) && !matches);
    furi_check(version_matches_range("2.10.4",">2.10.3,<=2.10.4",&matches) && matches);
    const char* bad_versions[]={"+2.10.3"," 2.10.3","2.10","2.10.3x"};
    for(size_t i=0U;i<sizeof(bad_versions)/sizeof(bad_versions[0]);i++) {
        matches=true;
        furi_check(!version_matches_range(bad_versions[i],">=2.0.0,<3.0.0",&matches));
        furi_check(matches);
    }
    const char* bad_ranges[]={">=2.0.0",">=3.0.0,<2.0.0",">=+2.0.0,<3.0.0",">=2.0.0,<3.0.0,<=4.0.0",">=2.0.0,<=2.0.0"};
    for(size_t i=0U;i<sizeof(bad_ranges)/sizeof(bad_ranges[0]);i++) {
        matches=true;
        furi_check(!version_matches_range("2.5.0",bad_ranges[i],&matches));
        furi_check(matches);
    }

    return 0;
}
static bool parse_version_strict(const char* text,Version* output) {
    if(!text || !output) { return false; }
    size_t dots=0U;
    size_t digits=0U;
    for(size_t i=0U;text[i]!='\0';i++) {
        if(text[i]=='.') {
            if(digits==0U || dots>=2U) { return false; }
            dots++;
            digits=0U;
        } else if(text[i]>='0' && text[i]<='9') {
            digits++;
        } else {
            return false;
        }
    }
    if(dots!=2U || digits==0U) { return false; }
    Version staged={0};
    if(!parse_version(text,&staged)) { return false; }
    *output=staged;
    return true;
}
static bool parse_constraint(const char* text,size_t length,bool* is_lower,bool* inclusive,Version* bound) {
    if(!text || !is_lower || !inclusive || !bound || length<6U) { return false; }
    size_t pos=0U;
    char first=text[pos++];
    if(first!='>' && first!='<') { return false; }
    bool equal=false;
    if(pos<length && text[pos]=='=') { equal=true; pos++; }
    char version_text[32];
    size_t version_len=length-pos;
    if(version_len==0U || version_len>=sizeof(version_text)) { return false; }
    memcpy(version_text,text+pos,version_len);
    version_text[version_len]='\0';
    Version parsed={0};
    if(!parse_version_strict(version_text,&parsed)) { return false; }
    *is_lower=(first=='>');
    *inclusive=equal;
    *bound=parsed;
    return true;
}
static bool version_matches_range(const char* version_text,const char* range_text,bool* matches) {
    if(!version_text || !range_text || !matches) { return false; }
    Version candidate={0};
    if(!parse_version_strict(version_text,&candidate)) { return false; }
    const char* comma=strchr(range_text,',');
    if(!comma || strchr(comma+1,',')) { return false; }
    bool first_lower=false,first_inclusive=false,second_lower=false,second_inclusive=false;
    Version first={0},second={0};
    size_t first_len=(size_t)(comma-range_text);
    if(!parse_constraint(range_text,first_len,&first_lower,&first_inclusive,&first) || !parse_constraint(comma+1,strlen(comma+1),&second_lower,&second_inclusive,&second) || first_lower==second_lower) { return false; }
    Version lower=first_lower?first:second;
    Version upper=first_lower?second:first;
    bool include_lower=first_lower?first_inclusive:second_inclusive;
    bool include_upper=first_lower?second_inclusive:first_inclusive;
    int bounds=compare_versions(lower,upper);
    if(bounds>0 || (bounds==0 && !(include_lower && include_upper))) { return false; }
    int low_cmp=compare_versions(candidate,lower);
    int high_cmp=compare_versions(candidate,upper);
    bool result=(low_cmp>0 || (low_cmp==0 && include_lower)) && (high_cmp<0 || (high_cmp==0 && include_upper));
    *matches=result;
    return true;
}

int32_t b022_train_strint_02_app(void* p) {
    UNUSED(p);
    Version current = {0}, baseline = {0};
    furi_check(parse_version("2.10.3", &current));
    furi_check(parse_version("2.9.9", &baseline));
    furi_check(greater(current, baseline));
    furi_check(!parse_version("2.10.3.1", &current));

    bool matches=false;
    furi_check(version_matches_range("2.10.3",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("2.9.0",">=2.9.0,<3.0.0",&matches) && matches);
    furi_check(version_matches_range("3.0.0",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.8.9",">=2.9.0,<3.0.0",&matches) && !matches);
    furi_check(version_matches_range("2.10.3",">2.10.3,<=2.10.4",&matches) && !matches);
    furi_check(version_matches_range("2.10.4",">2.10.3,<=2.10.4",&matches) && matches);
    const char* bad_versions[]={"+2.10.3"," 2.10.3","2.10","2.10.3x"};
    for(size_t i=0U;i<sizeof(bad_versions)/sizeof(bad_versions[0]);i++) {
        matches=true;
        furi_check(!version_matches_range(bad_versions[i],">=2.0.0,<3.0.0",&matches));
        furi_check(matches);
    }
    const char* bad_ranges[]={">=2.0.0",">=3.0.0,<2.0.0",">=+2.0.0,<3.0.0",">=2.0.0,<3.0.0,<=4.0.0",">=2.0.0,<=2.0.0"};
    for(size_t i=0U;i<sizeof(bad_ranges)/sizeof(bad_ranges[0]);i++) {
        matches=true;
        furi_check(!version_matches_range("2.5.0",bad_ranges[i],&matches));
        furi_check(matches);
    }

    return 0;
}
