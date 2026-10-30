#include <furi.h>
#include #include <lib/toolbox/args.h>

int32_t b002_train_args_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("\"two words\"  tail");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_probably_quoted_string_and_trim(args, word));
    furi_check(furi_string_equal_str(word, "two words"));
    furi_check(furi_string_equal_str(args, "tail"));
    furi_string_free(word); furi_string_free(args);
    return 0;
}
