#include <furi.h>
#include <lib/toolbox/path.h>
#include <string.h>

static bool append_relative_component(FuriString* path,const char* suffix){
    if(!path||!suffix||suffix[0]=='\0'||suffix[0]=='/'||suffix[0]=='\\')return false;
    size_t n=strlen(suffix),start=0U;
    for(size_t i=0U;i<=n;i++){
        if(i==n||suffix[i]=='/'||suffix[i]=='\\'){
            size_t len=i-start;
            if(len==2U&&suffix[start]=='.'&&suffix[start+1U]=='.')return false;
            start=i+1U;
        }
    }
    FuriString* candidate=furi_string_alloc();furi_string_set(candidate,path);path_append(candidate,suffix);
    furi_string_set(path,candidate);furi_string_free(candidate);return true;
}


int32_t b002_train_path_05_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str(" /data/// ");
    path_append(path, " /exports/ ");
    furi_check(furi_string_equal_str(path, "/data/exports"));
    furi_check(append_relative_component(path,"logs/2026/report.bin"));
    furi_check(furi_string_equal_str(path,"/data/exports/logs/2026/report.bin"));
    furi_check(!append_relative_component(path,"../boot"));
    furi_check(furi_string_equal_str(path,"/data/exports/logs/2026/report.bin"));
    furi_check(!append_relative_component(path,"cache/../../secrets"));
    furi_check(furi_string_equal_str(path,"/data/exports/logs/2026/report.bin"));
    furi_check(!append_relative_component(path,"/etc/key"));
    furi_check(furi_string_equal_str(path,"/data/exports/logs/2026/report.bin"));
    furi_string_free(path);
    return 0;
}
