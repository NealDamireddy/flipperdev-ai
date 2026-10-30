#include <furi.h>
#include <lib/toolbox/version.h>
#include <string.h>


int32_t b007_test_version_03_main(void* context) {
    UNUSED(context);
    const Version* v = version_get(); furi_check(v);
    furi_check(strcmp(version_get_gitbranchnum(v), "0") == 0);
    furi_check(strcmp(version_get_gitbranchnum(NULL), "0") == 0);
    return 0;
}
