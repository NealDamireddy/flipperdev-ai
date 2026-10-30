#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>

int32_t b005_train_args_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("--count 5 --mode \"fast scan\" --mystery");
    FuriString* option = furi_string_alloc();
    FuriString* value = furi_string_alloc();
    int count = 0;
    furi_check(args_read_string_and_trim(args, option) && furi_string_equal_str(option, "--count"));
    furi_check(args_read_int_and_trim(args, &count) && count == 5);
    furi_check(args_read_string_and_trim(args, option) && furi_string_equal_str(option, "--mode"));
    furi_check(args_read_probably_quoted_string_and_trim(args, value));
    furi_check(furi_string_equal_str(value, "fast scan"));
    bool accepted = furi_string_empty(args);
    furi_check(!accepted);
    furi_string_free(value); furi_string_free(option); furi_string_free(args);
    return 0;
}
