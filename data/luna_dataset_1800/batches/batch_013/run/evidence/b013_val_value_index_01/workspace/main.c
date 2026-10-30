#include <furi.h>
#include <lib/toolbox/value_index.h>

int32_t b013_val_value_index_01_main(void* context) {
    UNUSED(context);
    const float values[] = {100.0f, 101.0f};
    const float query = 100.5f;
    furi_check(query - values[0] < values[0] * 0.01f);
    furi_check(values[1] - query < values[1] * 0.01f);
    furi_check(value_index_float(query, values, 2U) == 0U);
    return 0;
}
