#include <furi.h>
#include <lib/toolbox/value_index.h>
#include <math.h>


int32_t b007_val_value_index_03_main(void* context) {
    UNUSED(context);
    const float values[] = {30.0f, 100.0f};
    furi_check(value_index_float(100.9f, values, 2U) == 1U);
    size_t missing = value_index_float(101.01f, values, 2U); furi_check(missing == 0U && fabsf(values[0] - 101.01f) > fabsf(values[0] * 0.01f) && fabsf(values[1] - 101.01f) > fabsf(values[1] * 0.01f));
    return 0;
}
