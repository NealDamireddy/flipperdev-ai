#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/path.h>

int32_t b006_train_path_01_app(void* context) {
    UNUSED(context);
FuriString* p=furi_string_alloc_set_str("/ext/inbox/shift-2.log"); FuriString* leaf=furi_string_alloc(); FuriString* ext=furi_string_alloc(); FuriString* dir=furi_string_alloc(); FuriString* out=furi_string_alloc();
    path_extract_basename(furi_string_get_cstr(p),leaf); path_extract_ext_str(p,ext); path_extract_dirname(furi_string_get_cstr(p),dir);
    furi_check(furi_string_equal_str(leaf,"shift-2.log") && furi_string_equal_str(ext,".log"));
    furi_string_printf(out,"%s/shift-2.processed",furi_string_get_cstr(dir)); furi_check(furi_string_equal_str(out,"/ext/inbox/shift-2.processed"));
    furi_string_free(out); furi_string_free(dir); furi_string_free(ext); furi_string_free(leaf); furi_string_free(p);
    return 0;
}
