#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/str_buffer.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_str_02_app(void* context) {
    UNUSED(context);
FuriString* source=furi_string_alloc_set_str("mode=slow;retry=2"); FuriString* work=furi_string_alloc(); furi_string_set(work,source);
    furi_string_replace_at(work,5U,4U,"fast");
    furi_check(furi_string_equal_str(source,"mode=slow;retry=2")); furi_check(furi_string_equal_str(work,"mode=fast;retry=2"));
    furi_string_free(work); furi_string_free(source);
    return 0;
}
