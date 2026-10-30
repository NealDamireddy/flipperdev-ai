#include <furi.h>
#include <lib/toolbox/value_index.h>

int32_t b013_val_value_index_02_main(void* context) {
    UNUSED(context);
    const float values[] = {0.0f, 0.0005f};
    const float query = 0.000499f;
    furi_check(query != values[0]);
    furi_check(query - values[0] > values[0] * 0.01f);
    furi_check(values[1] - query < values[1] * 0.01f);
    furi_check(value_index_float(query, values, 2U) == 1U);
    return 0;
}
