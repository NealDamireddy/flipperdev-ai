#include <furi.h>
#include <lib/toolbox/version.h>
#include <string.h>


int32_t b007_test_version_02_main(void* context) {
    UNUSED(context);
    const Version* v = version_get(); furi_check(v);
    const char* version = version_get_version(v); const char* date = version_get_builddate(v);
    furi_check(version && date);
    furi_check(strcmp(version, version_get_version(NULL)) == 0); furi_check(strcmp(date, version_get_builddate(NULL)) == 0);
    return 0;
}
