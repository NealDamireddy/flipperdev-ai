#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_02_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc();
    FuriString* word = furi_string_alloc_set_str("keep");
    furi_check(!args_read_string_and_trim(args, word));
    furi_check(furi_string_empty(args));
    furi_check(furi_string_equal_str(word, "keep"));
    furi_string_free(word); furi_string_free(args);
    return 0;
}
