#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>

static bool parse_options(FuriString* args, FuriString* name_out, int* count_out) {
    FuriString* name = furi_string_alloc();
    int count = 0;
    bool have_name = false, have_count = false;
    bool ok = true;
    while(!furi_string_empty(args) && ok) {
        FuriString* option = furi_string_alloc();
        ok = args_read_string_and_trim(args, option);
        if(ok && furi_string_equal_str(option, "--name") && !have_name) {
            ok = args_read_probably_quoted_string_and_trim(args, name);
            have_name = ok;
        } else if(ok && furi_string_equal_str(option, "--count") && !have_count) {
            ok = args_read_int_and_trim(args, &count);
            have_count = ok;
        } else {
            ok = false;
        }
        furi_string_free(option);
    }
    ok = ok && have_name && have_count && furi_string_empty(args);
    if(ok) { furi_string_set(name_out, name); *count_out = count; }
    furi_string_free(name);
    return ok;
}

int32_t b022_train_args_01_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("--name \"West Wing\" --count 3");
    FuriString* name = furi_string_alloc_set_str("old");
    int count = -1;
    furi_check(parse_options(args, name, &count));
    furi_check(furi_string_equal_str(name, "West Wing") && count == 3);
    furi_string_set_str(args, "--count 4 --count 5 --name west");
    furi_check(!parse_options(args, name, &count));
    furi_check(furi_string_equal_str(name, "West Wing") && count == 3);
    furi_string_free(name); furi_string_free(args);
    return 0;
}
