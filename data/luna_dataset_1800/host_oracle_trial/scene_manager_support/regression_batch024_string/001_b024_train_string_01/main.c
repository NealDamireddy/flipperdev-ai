#include <furi.h>
#include <furi/core/string.h>

static bool label_prefix(const FuriString* input, size_t limit, FuriString* output) {
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t chars = 0U, prefix_bytes = 0U;
    size_t n = furi_string_size(input);
    for(size_t i = 0; i < n; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) return false;
        if(state == FuriStringUTF8StateStarting) {
            chars++;
            if(chars <= limit) prefix_bytes = i + 1U;
        }
    }
    if(state != FuriStringUTF8StateStarting) return false;
    if(chars <= limit) { furi_string_set((FuriString*)output, (FuriString*)input); return true; }
    furi_string_set_n((FuriString*)output, input, 0U, prefix_bytes);
    furi_string_utf8_push((FuriString*)output, 0x2026U);
    return true;
}

int32_t b024_train_string_01_app(void* p) {
    UNUSED(p);
    FuriString* source = furi_string_alloc_set_str("Alárm-49");
    FuriString* result = furi_string_alloc_set_str("prior");
    furi_check(label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    furi_check(furi_string_utf8_length(result) == 7U);
    const char incomplete_bytes[] = {'A', (char)0xC3, '\0'};
    furi_string_set_str(source, incomplete_bytes);
    furi_check(!label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    furi_string_free(result); furi_string_free(source);
    return 0;
}
