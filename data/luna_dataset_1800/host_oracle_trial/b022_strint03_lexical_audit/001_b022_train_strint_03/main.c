#include <furi.h>
#include <lib/toolbox/strint.h>
#include <string.h>

static bool parse_pair(const char* text, uint32_t* value, char delimiter) {
    char* end = NULL;
    if(strint_to_uint32(text, &end, value, 10U) != StrintParseNoError) return false;
    if(end - text != 2) return false;
    return delimiter ? *end == delimiter : *end == '\0';
}

static bool parse_time(const char* text, uint32_t* seconds) {
    uint32_t h, m, s;
    if(!parse_pair(text, &h, ':')) return false;
    const char* p = strchr(text, ':') + 1;
    if(!parse_pair(p, &m, ':')) return false;
    p = strchr(p, ':') + 1;
    if(!parse_pair(p, &s, 0) || m >= 60U || s >= 60U) return false;
    *seconds = h * 3600U + m * 60U + s;
    return true;
}

int32_t b022_train_strint_03_app(void* p) {
    UNUSED(p);
    uint32_t elapsed = 99U;
    furi_check(parse_time("01:02:03", &elapsed));
    furi_check(elapsed == 3723U);
    furi_check(!parse_time("00:61:03", &elapsed));
    furi_check(elapsed == 3723U);
    furi_check(!parse_time("1:02:03", &elapsed));
    furi_check(!parse_time("+1:02:03", &elapsed));
    furi_check(elapsed == 3723U);
    furi_check(!parse_time(" 1:02:03", &elapsed));
    furi_check(elapsed == 3723U);
    furi_check(!parse_time("01: 2:03", &elapsed));
    furi_check(elapsed == 3723U);
    furi_check(!parse_time("01:+2:03", &elapsed));
    furi_check(elapsed == 3723U);
    return 0;
}
