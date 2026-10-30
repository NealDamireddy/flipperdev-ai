#include <furi.h>
#include <furi/core/string.h>
#include <stdint.h>

static bool valid_utf8_boundary(const FuriString* input, size_t offset, size_t* size_out) {
    if(input == NULL || size_out == NULL) {
        return false;
    }
    size_t size = furi_string_size(input);
    if(offset > size) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    bool boundary = offset == 0U;
    for(size_t i = 0U; i < size; i++) {
        if(i == offset && state == FuriStringUTF8StateStarting) {
            boundary = true;
        }
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) {
            return false;
        }
        if(state == FuriStringUTF8StateStarting && i + 1U == offset) {
            boundary = true;
        }
    }
    if(state != FuriStringUTF8StateStarting) {
        return false;
    }
    if(offset == size) {
        boundary = true;
    }
    if(!boundary) {
        return false;
    }
    *size_out = size;
    return true;
}

static bool label_prefix(const FuriString* input, size_t limit, FuriString* output) {
    if(input == NULL || output == NULL) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t chars = 0U;
    size_t prefix_bytes = 0U;
    size_t size = furi_string_size(input);
    for(size_t i = 0U; i < size; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) {
            return false;
        }
        if(state == FuriStringUTF8StateStarting) {
            chars++;
            if(chars <= limit) {
                prefix_bytes = i + 1U;
            }
        }
    }
    if(state != FuriStringUTF8StateStarting) {
        return false;
    }
    if(chars <= limit) {
        furi_string_set((FuriString*)output, (FuriString*)input);
        return true;
    }
    furi_string_set_n((FuriString*)output, (FuriString*)input, 0U, prefix_bytes);
    furi_string_utf8_push((FuriString*)output, 0x2026U);
    return true;
}

static bool label_page(
    const FuriString* input,
    size_t byte_offset,
    size_t max_codepoints,
    FuriString* output,
    size_t* next_offset,
    bool* more) {
    if(input == NULL || output == NULL || next_offset == NULL || more == NULL || max_codepoints == 0U) {
        return false;
    }
    size_t size = 0U;
    if(!valid_utf8_boundary(input, byte_offset, &size)) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t seen = 0U;
    size_t end = byte_offset;
    for(size_t i = byte_offset; i < size; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateStarting) {
            seen++;
            end = i + 1U;
            if(seen == max_codepoints) {
                break;
            }
        }
    }
    FuriString* staged = furi_string_alloc();
    furi_string_set_n(staged, (FuriString*)input, byte_offset, end - byte_offset);
    furi_string_set(output, staged);
    furi_string_free(staged);
    *next_offset = end;
    *more = end < size;
    return true;
}

static bool label_wrap_line(
    const FuriString* input,
    size_t byte_offset,
    size_t max_codepoints,
    FuriString* output,
    size_t* next_offset,
    bool* more) {
    if(input == NULL || output == NULL || next_offset == NULL || more == NULL || max_codepoints == 0U) {
        return false;
    }
    size_t size = 0U;
    if(!valid_utf8_boundary(input, byte_offset, &size)) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t count = 0U;
    size_t end = byte_offset;
    size_t next = byte_offset;
    size_t last_space = SIZE_MAX;
    bool forced_break = false;
    for(size_t i = byte_offset; i < size; i++) {
        uint8_t byte = furi_string_get_char(input, i);
        if(state == FuriStringUTF8StateStarting && byte == '\n') {
            end = i;
            next = i + 1U;
            forced_break = true;
            break;
        }
        if(state == FuriStringUTF8StateStarting && byte == ' ') {
            last_space = i;
        }
        furi_string_utf8_decode(byte, &state, &value);
        if(state == FuriStringUTF8StateStarting) {
            count++;
            end = i + 1U;
            if(count == max_codepoints) {
                next = end;
                break;
            }
        }
    }
    if(!forced_break && count < max_codepoints) {
        end = size;
        next = size;
    } else if(!forced_break && last_space != SIZE_MAX) {
        end = last_space;
        next = last_space + 1U;
    }
    FuriString* staged = furi_string_alloc();
    furi_string_set_n(staged, (FuriString*)input, byte_offset, end - byte_offset);
    furi_string_set(output, staged);
    furi_string_free(staged);
    *next_offset = next;
    *more = next < size;
    return true;
}

static void verify_wrapping(void) {
    FuriString* source = furi_string_alloc_set_str("one two\nécole-wide");
    FuriString* line = furi_string_alloc_set_str("prior");
    size_t next = 999U;
    bool more = false;
    furi_check(label_wrap_line(source, 0U, 6U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "one") && next == 4U && more);
    furi_check(label_wrap_line(source, next, 6U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "two") && next == 8U && more);
    furi_check(label_wrap_line(source, next, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "école") && next == 14U && more);
    furi_check(label_wrap_line(source, next, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "-wide") && next == 19U && !more);
    furi_string_set_str(line, "preserved");
    next = 777U;
    more = true;
    furi_check(!label_wrap_line(source, 9U, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "preserved") && next == 777U && more);
    furi_check(!label_wrap_line(source, 0U, 0U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "preserved") && next == 777U && more);
    furi_string_free(line);
    furi_string_free(source);
}

int32_t b024_train_string_01_app(void* p) {
    UNUSED(p);
    FuriString* source = furi_string_alloc_set_str("Alárm-49");
    FuriString* result = furi_string_alloc_set_str("prior");
    furi_check(label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    furi_check(furi_string_utf8_length(result) == 7U);
    FuriString* page = furi_string_alloc_set_str("prior");
    FuriString* joined = furi_string_alloc();
    size_t next = 999U;
    bool more = false;
    furi_check(label_page(source, 0U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "Alá") && next == 4U && more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(label_page(source, next, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "rm-") && next == 7U && more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(label_page(source, next, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "49") && next == 9U && !more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(furi_string_equal(joined, source));
    furi_string_set_str(page, "keep");
    next = 777U;
    more = false;
    furi_check(!label_page(source, 3U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U && !more);
    furi_check(!label_page(source, 0U, 0U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U);
    const char incomplete_bytes[] = {'A', (char)0xC3, '\0'};
    furi_string_set_str(source, incomplete_bytes);
    furi_check(!label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    next = 777U;
    more = false;
    furi_check(!label_page(source, 0U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U && !more);
    verify_wrapping();
    furi_string_free(joined);
    furi_string_free(page);
    furi_string_free(result);
    furi_string_free(source);
    return 0;
}
