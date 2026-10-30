#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>

int32_t b006_train_args_02_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("ERASE 12"); FuriString* op=furi_string_alloc();
    furi_check(args_read_string_and_trim(args,op));
    bool accepted=furi_string_equal_str(op,"READ") || furi_string_equal_str(op,"STATUS");
    furi_check(!accepted && !furi_string_empty(args)); furi_string_free(op); furi_string_free(args);
    return 0;
}
