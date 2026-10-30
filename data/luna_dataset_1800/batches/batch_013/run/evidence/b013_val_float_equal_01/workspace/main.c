#include <furi.h>
#include <float.h>
#include <math.h>
#include <lib/toolbox/float_tools.h>

int32_t b013_val_float_equal_01_main(void* context) {
    UNUSED(context);
    const float positive_infinity = INFINITY;
    const float quiet_nan = NAN;
    furi_check(float_is_equal(0.0f, -0.0f));
    furi_check(!float_is_equal(quiet_nan, 1.0f));
    furi_check(!float_is_equal(positive_infinity, positive_infinity));
    furi_check(float_is_equal(FLT_MAX, positive_infinity));
    return 0;
}
