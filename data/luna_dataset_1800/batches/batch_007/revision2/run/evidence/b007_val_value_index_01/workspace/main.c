#include <furi.h>
#include <lib/toolbox/value_index.h>


int32_t b007_val_value_index_01_main(void* context) {
    UNUSED(context);
    const int32_t values[] = {4, 12, 19};
    furi_check(value_index_int32(12, values, 3U) == 1U);
    size_t missing = value_index_int32(11, values, 3U); furi_check(missing == 0U && values[missing] != 11);
    return 0;
}
