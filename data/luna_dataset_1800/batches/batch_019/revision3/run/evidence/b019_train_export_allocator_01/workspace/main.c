#include <furi.h>
#include <lib/toolbox/path.h>
#include <string.h>
#include <inttypes.h>

#define REQUEST_LIMIT 4U
#define SUFFIX_LIMIT 32U

static bool name_is_used(
    const FuriString* candidate,
    const char* const reserved[],
    size_t reserved_count,
    FuriString* const chosen[],
    size_t chosen_count) {
    for(size_t i = 0U; i < reserved_count; ++i) {
        if(furi_string_equal_str(candidate, reserved[i])) return true;
    }
    for(size_t i = 0U; i < chosen_count; ++i) {
        if(furi_string_equal(candidate, chosen[i])) return true;
    }
    return false;
}

static bool plan_batch(
    const char* const requests[],
    size_t request_count,
    const char* destination,
    const char* const reserved[],
    size_t reserved_count,
    FuriString* published) {
    if(!requests || !destination || !published || request_count == 0U || request_count > REQUEST_LIMIT) {
        return false;
    }
    FuriString* staged = furi_string_alloc();
    FuriString* path_text = furi_string_alloc();
    FuriString* base = furi_string_alloc();
    FuriString* extension = furi_string_alloc();
    FuriString* candidate = furi_string_alloc();
    FuriString* output_path = furi_string_alloc();
    FuriString* chosen[REQUEST_LIMIT] = {0};
    furi_check(staged && path_text && base && extension && candidate && output_path);
    bool valid = true;

    for(size_t i = 0U; i < request_count; ++i) {
        if(!path_contains_only_ascii(requests[i])) {
            valid = false;
            break;
        }
        furi_string_set_str(path_text, requests[i]);
        path_extract_filename_no_ext(requests[i], base);
        path_extract_ext_str(path_text, extension);
        if(furi_string_size(base) == 0U || furi_string_size(extension) < 2U) {
            valid = false;
            break;
        }

        bool selected = false;
        for(uint32_t suffix = 0U; suffix <= SUFFIX_LIMIT; ++suffix) {
            furi_string_set(candidate, base);
            if(suffix > 0U) furi_string_cat_printf(candidate, "~%" PRIu32, suffix);
            furi_string_cat(candidate, extension);
            if(!name_is_used(candidate, reserved, reserved_count, chosen, i)) {
                selected = true;
                break;
            }
        }
        if(!selected) {
            valid = false;
            break;
        }

        chosen[i] = furi_string_alloc_set(candidate);
        furi_check(chosen[i]);
        path_concat(destination, furi_string_get_cstr(candidate), output_path);
        if(i > 0U) furi_string_cat_str(staged, "\n");
        furi_string_cat(staged, output_path);
    }

    if(valid) furi_string_swap(published, staged);
    for(size_t i = 0U; i < request_count; ++i) {
        if(chosen[i]) furi_string_free(chosen[i]);
    }
    furi_string_free(output_path);
    furi_string_free(candidate);
    furi_string_free(extension);
    furi_string_free(base);
    furi_string_free(path_text);
    furi_string_free(staged);
    return valid;
}

int32_t b019_train_export_allocator_01_main(void* context) {
    UNUSED(context);
    const char* const reserved[] = {"release.v2.txt", "release.v2~1.txt", "archive.tar.gz"};
    const char* const requests[] = {
        "incoming/release.v2.txt",
        "incoming/release.v2.txt",
        "incoming/archive.tar.gz",
    };
    const char* const invalid_requests[] = {"incoming/next.txt", "incoming/caf\xC3\xA9.txt"};
    FuriString* published = furi_string_alloc_set_str("previous-result");
    furi_check(published);
    furi_check(plan_batch(requests, 3U, "/memory/export/", reserved, 3U, published));
    furi_check(furi_string_equal_str(
        published,
        "/memory/export/release.v2~2.txt\n/memory/export/release.v2~3.txt\n/memory/export/archive.tar~1.gz"));
    furi_check(!plan_batch(invalid_requests, 2U, "/memory/export/", reserved, 3U, published));
    furi_check(furi_string_equal_str(
        published,
        "/memory/export/release.v2~2.txt\n/memory/export/release.v2~3.txt\n/memory/export/archive.tar~1.gz"));
    furi_string_free(published);
    return 0;
}
