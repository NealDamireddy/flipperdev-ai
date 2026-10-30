#include <furi.h>
#include <furi/core/string.h>

static bool valid_profile_name(const FuriString* candidate) {
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue unicode = 0U;
    size_t count = 0U;
    for(size_t i = 0; i < furi_string_size(candidate); i++) {
        furi_string_utf8_decode(furi_string_get_char(candidate, i), &state, &unicode);
        if(state == FuriStringUTF8StateError) return false;
        if(state == FuriStringUTF8StateStarting) {
            if(unicode < 0x20U || unicode == 0x7FU) return false;
            count++;
            if(count > 12U) return false;
        }
    }
    return state == FuriStringUTF8StateStarting && count > 0U;
}

static bool apply_profile_name(FuriString* stored, const FuriString* candidate) {
    if(!valid_profile_name(candidate)) return false;
    furi_string_set(stored, (FuriString*)candidate);
    return true;
}

int32_t b026_train_str_01_app(void* p) {
    UNUSED(p);
    FuriString* stored = furi_string_alloc_set_str("Hall Sensor");
    FuriString* candidate = furi_string_alloc_set_str("Dépôt 1");
    furi_check(apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char tabbed[] = {'R','o','o','m','\t','1','\0'};
    furi_string_set_str(candidate, tabbed);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char incomplete[] = {'X',(char)0xC3,'\0'};
    furi_string_set_str(candidate, incomplete);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char too_many[] = "ABCDEFGHIJKLM";
    furi_string_set_str(candidate, too_many);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    const char bad_continuation[] = {'X', (char)0xC3, 'A', '\0'};
    furi_string_set_str(candidate, bad_continuation);
    furi_check(!apply_profile_name(stored, candidate));
    furi_check(furi_string_equal_str(stored, "Dépôt 1"));
    furi_string_free(candidate); furi_string_free(stored);
    return 0;
}
