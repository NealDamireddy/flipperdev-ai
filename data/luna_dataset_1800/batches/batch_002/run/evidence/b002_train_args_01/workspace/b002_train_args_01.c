#include <furi.h>
#include #include <lib/toolbox/args.h>

int32_t b002_train_args_01_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("-12   next");
    int value = 0;
    furi_check(args_read_int_and_trim(args, &value));
    furi_check(value == -12);
    furi_check(furi_string_equal_str(args, "next"));
    furi_string_free(args);
    return 0;
}
