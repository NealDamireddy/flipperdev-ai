#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_05_app(void* p) {
    UNUSED(p);
    FuriString* negative = furi_string_alloc_set_str("-1s");
    FuriString* unit = furi_string_alloc_set_str("3d");
    uint32_t milliseconds = 99U;
    furi_check(!args_read_duration(negative, &milliseconds, NULL));
    furi_check(milliseconds == 99U);
    furi_check(!args_read_duration(unit, &milliseconds, NULL));
    furi_check(milliseconds == 99U);
    furi_string_free(unit); furi_string_free(negative);
    return 0;
}
