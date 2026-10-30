#include <furi.h>
#include <float.h>
#include <lib/toolbox/float_tools.h>


int32_t b007_val_float_equal_02_main(void* context) {
    UNUSED(context);
    const float one_ulp = 1.00000011920928955078125f; /* 1 + 2^-23 */
    const float two_ulp = 1.0000002384185791015625f; /* 1 + 2 * 2^-23 */
    furi_check(float_is_equal(1.0f, one_ulp)); furi_check(!float_is_equal(1.0f, two_ulp));
    return 0;
}
