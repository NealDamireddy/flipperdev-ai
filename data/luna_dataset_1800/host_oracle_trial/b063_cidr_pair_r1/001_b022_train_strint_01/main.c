#include <furi.h>
#include <lib/toolbox/strint.h>

static bool parse_ipv4(const char* text, uint32_t* out) {
    uint32_t octets[4];
    const char* cursor = text;
    for(size_t i = 0; i < 4U; i++) {
        const char* digits = cursor;
        while(*cursor >= '0' && *cursor <= '9') cursor++;
        if(cursor == digits) return false;
        if(i < 3U) {
            if(*cursor != '.') return false;
        } else if(*cursor != '\0') {
            return false;
        }
        char* end = NULL;
        uint32_t value = 0U;
        if(strint_to_uint32(digits, &end, &value, 10U) != StrintParseNoError || end != cursor || value > 255U) return false;
        octets[i] = value;
        if(i < 3U) cursor++;
    }
    *out = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3];
    return true;
}

int32_t b022_train_strint_01_app(void* p) {
    UNUSED(p);
    uint32_t address = 0xDEADBEEFU;
    furi_check(parse_ipv4("192.168.1.7", &address));
    furi_check(address == 0xC0A80107U);
    const char* invalid[] = {
        "+192.168.1.7", " 192.168.1.7", "192. 168.1.7", "192.168.1",
        "192.168.1.7.8", "192.168.1.4294967296", "192.168.1.7x", "192.168.1.-7"
    };
    for(size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++) {
        furi_check(!parse_ipv4(invalid[i], &address));
        furi_check(address == 0xC0A80107U);
    }
    return 0;
}
