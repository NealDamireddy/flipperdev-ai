#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_01_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("-3.5e1 next");
    float value = 0.0f;
    furi_check(args_read_float_and_trim(args, &value));
    furi_check(value == -35.0f);
    furi_check(furi_string_equal_str(args, "next"));
    furi_string_free(args);
    return 0;
}
