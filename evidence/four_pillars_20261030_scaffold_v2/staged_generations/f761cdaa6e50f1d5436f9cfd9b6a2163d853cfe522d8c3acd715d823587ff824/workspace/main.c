#include <furi.h>
#include <flipper_format/flipper_format.h>

int32_t baseline_app(void* context) {
    (void)context;
    FlipperFormat* ff = flipper_format_alloc();
    flipper_format_string_write(ff, "key1", "value1");
    flipper_format_string_write(ff, "key2", "value2");
    bool key1_exists = flipper_format_has_key(ff, "key1");
    bool key2_exists = flipper_format_has_key(ff, "key2");
    uint32_t key1_count = flipper_format_get_num_values(ff, "key1");
    furi_check(key1_exists);
    furi_check(key2_exists);
    furi_check(key1_count == 1);
    flipper_format_free(ff);
    return 0;
}
