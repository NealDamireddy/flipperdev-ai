#include <furi.h>
#include #include <lib/toolbox/args.h>

int32_t b002_train_args_02_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("--4 rest");
    int value = 77;
    furi_check(!args_read_int_and_trim(args, &value));
    furi_check(value == 77);
    furi_check(furi_string_equal_str(args, "--4 rest"));
    furi_string_free(args);
    return 0;
}
