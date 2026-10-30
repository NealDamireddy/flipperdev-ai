#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_04_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("2H");
    uint32_t milliseconds = 0U;
    furi_check(args_read_duration(args, &milliseconds, NULL));
    furi_check(milliseconds == 7200000U);
    furi_string_free(args);
    return 0;
}
