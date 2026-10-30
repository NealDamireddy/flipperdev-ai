#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/str_buffer.h>

int32_t b005_train_str_03_app(void* p) {
    UNUSED(p);
    StrBuffer tokens = {0};
    FuriString* scratch = furi_string_alloc_set_str("ALPHA");
    const char* first = str_buffer_make_owned_clone(&tokens, furi_string_get_cstr(scratch));
    furi_string_reset(scratch);
    furi_string_set_str(scratch, "BETA");
    const char* second = str_buffer_make_owned_clone(&tokens, furi_string_get_cstr(scratch));
    furi_string_reset(scratch);
    furi_check(strcmp(first, "ALPHA") == 0 && strcmp(second, "BETA") == 0);
    furi_check(tokens.n_owned_strings == 2U && tokens.owned_strings != NULL);
    str_buffer_clear_all_clones(&tokens);
    furi_check(tokens.owned_strings == NULL);
    furi_string_free(scratch);
    return 0;
}
