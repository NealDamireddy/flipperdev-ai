#include <furi.h>
#include <lib/toolbox/strint.h>
#include <string.h>

static bool ascii_digit(char c) {
    return c >= '0' && c <= '9';
}

static bool parse_pair(const char* text, uint32_t* value, char delimiter) {
    size_t length = strlen(text);
    if(length < 2U || !ascii_digit(text[0]) || !ascii_digit(text[1])) return false;
    if(delimiter) {
        if(length < 3U || text[2] != delimiter) return false;
    } else if(length != 2U) {
        return false;
    }

    char* end = NULL;
    if(strint_to_uint32(text, &end, value, 10U) != StrintParseNoError) return false;
    return end == text + 2U;
}

static bool parse_time(const char* text, uint32_t* seconds) {
    uint32_t h, m, s;
    if(!parse_pair(text, &h, ':')) return false;
    const char* p = text + 3U;
    if(!parse_pair(p, &m, ':')) return false;
    p += 3U;
    if(!parse_pair(p, &s, 0) || m >= 60U || s >= 60U) return false;
    *seconds = h * 3600U + m * 60U + s;
    return true;
}

int32_t b022_train_strint_03_app(void* p) {
    UNUSED(p);
    uint32_t elapsed = 99U;
    furi_check(parse_time("01:02:03", &elapsed));
    furi_check(elapsed == 3723U);

    const char* invalid[] = {
        "00:61:03", "1:02:03", "001:02:03", "01:2:03", "01:002:03",
        "01:02:3", "01:02:003", "01:02:03x", "+1:02:03", "01:+2:03",
        "01:02:+3", "-1:02:03", "01:-2:03", "01:02:-3", " 1:02:03",
        "01: 2:03", "01:02: 3", "01:2x:03", "01:02:60"
    };
    for(size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++) {
        furi_check(!parse_time(invalid[i], &elapsed));
        furi_check(elapsed == 3723U);
    }
    const char* lexical_cases[] = {
        "+1:02:03", "01:+2:03", "01:02:+3",
        " 1:02:03", "01: 2:03", "01:02: 3",
        "-1:02:03", "01:-2:03", "01:02:-3",
        "", "1", "01", "01:", "01:02", "01:02:"
    };
    for(size_t i = 0; i < sizeof(lexical_cases) / sizeof(lexical_cases[0]); i++) {
        furi_check(!parse_time(lexical_cases[i], &elapsed));
        furi_check(elapsed == 3723U);
    }
    return 0;
}
