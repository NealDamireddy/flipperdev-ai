#include <furi.h>
#include <float.h>
#include <math.h>
#include <lib/toolbox/float_tools.h>


int32_t b007_val_float_equal_04_main(void* context) {
    UNUSED(context);
    const float base = 1048576.0f;
    furi_check(float_is_equal(base, base + 0.125f));
    furi_check(!float_is_equal(base, base + 0.25f));
    return 0;
}
