#include <furi.h>
#include <flipper_format/flipper_format.h>
#include <stdint.h>

typedef struct {
    uint64_t required[2];
    uint64_t optional[2];
} CapabilityRequest;

typedef struct {
    uint64_t selected[2];
} CapabilitySelection;

static FlipperFormat* make_request(const uint64_t* required, uint16_t required_count, const uint64_t* optional, uint16_t optional_count) {
    FlipperFormat* format = flipper_format_string_alloc();
    furi_check(format != NULL);
    furi_check(flipper_format_write_header_cstr(format, "CapabilityRequest", 1U));
    furi_check(flipper_format_write_hex_uint64(format, "Required", required, required_count));
    furi_check(flipper_format_write_hex_uint64(format, "Optional", optional, optional_count));
    return format;
}

static bool negotiate(FlipperFormat* format, const uint64_t supported[2], CapabilitySelection* output) {
    CapabilityRequest staged = {{0U, 0U}, {0U, 0U}};
    uint32_t value_count = 0U;
    if(!flipper_format_rewind(format) || !flipper_format_get_value_count(format, "Required", &value_count) || value_count != 2U) {
        return false;
    }
    if(!flipper_format_rewind(format) || !flipper_format_read_hex_uint64(format, "Required", staged.required, 2U)) {
        return false;
    }
    if(!flipper_format_rewind(format) || !flipper_format_get_value_count(format, "Optional", &value_count) || value_count != 2U) {
        return false;
    }
    if(!flipper_format_rewind(format) || !flipper_format_read_hex_uint64(format, "Optional", staged.optional, 2U)) {
        return false;
    }
    CapabilitySelection selected = {{0U, 0U}};
    for(size_t i = 0U; i < 2U; i++) {
        if((staged.required[i] & ~supported[i]) != 0U) {
            return false;
        }
        selected.selected[i] = staged.required[i] | (staged.optional[i] & supported[i]);
    }
    *output = selected;
    return true;
}

int32_t b068_test_format_uint64_capability_negotiation_01_app(void* context) {
    (void)context;
    static const uint64_t supported[2] = {UINT64_C(0x8000000000000001), UINT64_C(0x0000000000000040)};
    static const uint64_t required[2] = {UINT64_C(0x8000000000000000), UINT64_C(0x0000000000000040)};
    static const uint64_t optional[2] = {UINT64_C(0x0000000000000001), UINT64_C(0x0000000000000200)};
    CapabilitySelection selection = {{UINT64_MAX, UINT64_MAX}};
    FlipperFormat* valid = make_request(required, 2U, optional, 2U);
    furi_check(negotiate(valid, supported, &selection));
    furi_check(selection.selected[0] == UINT64_C(0x8000000000000001));
    furi_check(selection.selected[1] == UINT64_C(0x0000000000000040));
    flipper_format_free(valid);
    static const uint64_t unsupported_required[2] = {UINT64_C(0x4000000000000000), UINT64_C(0x0000000000000040)};
    CapabilitySelection published = {{UINT64_C(0x123456789ABCDEF0), UINT64_C(0x0FEDCBA987654321)}};
    CapabilitySelection snapshot = published;
    FlipperFormat* unsupported = make_request(unsupported_required, 2U, optional, 2U);
    furi_check(!negotiate(unsupported, supported, &published));
    furi_check(published.selected[0] == snapshot.selected[0] && published.selected[1] == snapshot.selected[1]);
    flipper_format_free(unsupported);
    FlipperFormat* short_record = make_request(required, 1U, optional, 2U);
    furi_check(!negotiate(short_record, supported, &published));
    furi_check(published.selected[0] == snapshot.selected[0] && published.selected[1] == snapshot.selected[1]);
    flipper_format_free(short_record);
    return 0;
}
