#include <furi.h>
#include #include <lib/toolbox/args.h>

int32_t b002_train_args_06_app(void* p) {
    UNUSED(p);
    FuriString* seconds = furi_string_alloc_set_str("1.25s");
    FuriString* implicit = furi_string_alloc_set_str("2");
    uint32_t ms = 0U;
    furi_check(args_read_duration(seconds, &ms, NULL));
    furi_check(ms == 1250U);
    furi_check(args_read_duration(implicit, &ms, "m"));
    furi_check(ms == 120000U);
    furi_string_free(seconds); furi_string_free(implicit);
    return 0;
}
