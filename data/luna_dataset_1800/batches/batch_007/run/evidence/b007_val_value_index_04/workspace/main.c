#include <furi.h>
#include <lib/toolbox/value_index.h>


int32_t b007_val_value_index_04_main(void* context) {
    UNUSED(context);
    const bool values[] = {true, false, false};
    furi_check(value_index_bool(false, values, 3U) == 1U);
    return 0;
}
