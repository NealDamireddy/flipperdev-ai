#include <furi.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

typedef struct {
    const char* name;
    uint32_t sample_rate;
} ProfileDraft;

static bool commit_draft(FlipperFormat* format, const ProfileDraft* draft) {
    if(!format || !draft || !draft->name || draft->name[0] == '\0') return false;
    if(draft->sample_rate < 100U || draft->sample_rate > 1000U) return false;
    const uint32_t sample_rate = draft->sample_rate;
    if(!flipper_format_insert_or_update_string_cstr(format, "ProfileName", draft->name)) return false;
    return flipper_format_insert_or_update_uint32(format, "SampleRate", &sample_rate, 1U);
}

static void verify_profile(FlipperFormat* format, const char* expected_name, uint32_t expected_rate) {
    FuriString* name = furi_string_alloc();
    uint32_t rate = 0U;
    furi_check(flipper_format_rewind(format));
    furi_check(flipper_format_read_string(format, "ProfileName", name));
    furi_check(strcmp(furi_string_get_cstr(name), expected_name) == 0);
    furi_check(flipper_format_read_uint32(format, "SampleRate", &rate, 1U));
    furi_check(rate == expected_rate);
    furi_string_free(name);
}

int32_t b055_test_format_profile_edit_01_app(void* context) {
    UNUSED(context);
    FlipperFormat* format = flipper_format_string_alloc();
    const uint32_t initial_rate = 200U;
    furi_check(flipper_format_write_header_cstr(format, "ProfileStore", 1U));
    furi_check(flipper_format_write_string_cstr(format, "ProfileName", "Workshop"));
    furi_check(flipper_format_write_uint32(format, "SampleRate", &initial_rate, 1U));
    const ProfileDraft invalid = {.name = "Aerial", .sample_rate = 50U};
    furi_check(!commit_draft(format, &invalid));
    verify_profile(format, "Workshop", 200U);
    const ProfileDraft valid = {.name = "FieldKit", .sample_rate = 640U};
    furi_check(commit_draft(format, &valid));
    verify_profile(format, "FieldKit", 640U);
    flipper_format_free(format);
    return 0;
}
