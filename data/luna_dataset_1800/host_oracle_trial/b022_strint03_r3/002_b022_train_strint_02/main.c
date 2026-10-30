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

int32_t b022_train_strint_02_app(void* p) {
    UNUSED(p);
    Version current = {0}, baseline = {0};
    furi_check(parse_version("2.10.3", &current));
    furi_check(parse_version("2.9.9", &baseline));
    furi_check(greater(current, baseline));
    furi_check(!parse_version("2.10.3.1", &current));
    return 0;
}
