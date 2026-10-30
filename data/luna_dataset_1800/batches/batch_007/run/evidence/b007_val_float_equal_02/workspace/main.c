#include <furi.h>
#include <float.h>
#include <math.h>
#include <lib/toolbox/float_tools.h>


int32_t b007_val_float_equal_02_main(void* context) {
    UNUSED(context);
    float one_ulp = nextafterf(1.0f, 2.0f);
    float two_ulp = nextafterf(one_ulp, 2.0f);
    furi_check(float_is_equal(1.0f, one_ulp)); furi_check(!float_is_equal(1.0f, two_ulp));
    return 0;
}
