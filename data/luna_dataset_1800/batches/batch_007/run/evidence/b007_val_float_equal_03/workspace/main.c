#include <furi.h>
#include <float.h>
#include <math.h>
#include <lib/toolbox/float_tools.h>


int32_t b007_val_float_equal_03_main(void* context) {
    UNUSED(context);
    const float tiny = 1.0e-20f;
    furi_check(float_is_equal(tiny, tiny));
    furi_check(!float_is_equal(0.0f, tiny));
    furi_check(!float_is_equal(tiny, 1.000002e-20f));
    return 0;
}
