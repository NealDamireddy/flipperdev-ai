#include <furi.h>
#include <lib/toolbox/version.h>
#include <string.h>


int32_t b007_test_version_01_main(void* context) {
    UNUSED(context);
    const Version* a = version_get(); const Version* b = version_get(); furi_check(a && a == b);
    furi_check(version_get_githash(a) == version_get_githash(NULL));
    furi_check(version_get_gitbranch(a) == version_get_gitbranch(NULL));
    return 0;
}
