#include <furi.h>
#include <lib/toolbox/strint.h>

static bool parse_ipv4(const char* text, uint32_t* out) {
    uint32_t octets[4];
    const char* cursor = text;
    for(size_t i = 0; i < 4U; i++) {
        char* end = NULL;
        uint32_t value = 0U;
        if(strint_to_uint32(cursor, &end, &value, 10U) != StrintParseNoError || end == cursor || value > 255U) return false;
        octets[i] = value;
        if(i < 3U) {
            if(*end != '.') return false;
            cursor = end + 1;
        } else if(*end != '\0') {
            return false;
        }
    }
    *out = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3];
    return true;
}

int32_t b022_train_strint_01_app(void* p) {
    UNUSED(p);
    uint32_t address = 0xDEADBEEFU;
    furi_check(parse_ipv4("192.168.1.7", &address));
    furi_check(address == 0xC0A80107U);
    furi_check(!parse_ipv4("192.168.1.300", &address));
    furi_check(address == 0xC0A80107U);
    return 0;
}
