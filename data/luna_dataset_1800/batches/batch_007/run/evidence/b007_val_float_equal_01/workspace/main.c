#include <furi.h>
#include <float.h>
#include <math.h>
#include <lib/toolbox/float_tools.h>


int32_t b007_val_float_equal_01_main(void* context) {
    UNUSED(context);
    furi_check(float_is_equal(3.25f, 3.25f)); furi_check(float_is_equal(-12.5f, -12.5f));
    furi_check(float_is_equal(0.0f, 0.0f)); furi_check(!float_is_equal(0.0f, 1.0f));
    return 0;
}
