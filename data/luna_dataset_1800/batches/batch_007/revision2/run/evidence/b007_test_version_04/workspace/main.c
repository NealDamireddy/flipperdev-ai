#include <furi.h>
#include <lib/toolbox/version.h>
#include <string.h>


int32_t b007_test_version_04_main(void* context) {
    UNUSED(context);
    const Version* v = version_get(); furi_check(v);
    uint8_t target = version_get_target(v); bool dirty = version_get_dirty_flag(v);
    const char* firmware = version_get_firmware_origin(v); const char* git = version_get_git_origin(v);
    furi_check(target == version_get_target(NULL) && dirty == version_get_dirty_flag(NULL));
    furi_check(firmware == version_get_firmware_origin(NULL) && git == version_get_git_origin(NULL));
    return 0;
}
