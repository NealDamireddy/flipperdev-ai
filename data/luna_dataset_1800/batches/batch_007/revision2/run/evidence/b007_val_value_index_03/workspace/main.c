#include <furi.h>
#include <lib/toolbox/value_index.h>


int32_t b007_val_value_index_03_main(void* context) {
    UNUSED(context);
    const float values[] = {30.0f, 100.0f};
    furi_check(value_index_float(100.9f, values, 2U) == 1U);
    size_t missing = value_index_float(101.01f, values, 2U);
    float d0 = 101.01f - values[0]; if(d0 < 0.0f) d0 = -d0;
    float d1 = 101.01f - values[1]; if(d1 < 0.0f) d1 = -d1;
    furi_check(missing == 0U && d0 > values[0] * 0.01f && d1 > values[1] * 0.01f);
    return 0;
}
