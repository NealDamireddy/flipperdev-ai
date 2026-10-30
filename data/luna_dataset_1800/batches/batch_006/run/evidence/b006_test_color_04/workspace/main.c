#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b006_test_color_04_main(void* context) {
    UNUSED(context);
    RgbColor rgb = {.r = 96U, .g = 96U, .b = 96U}; HsvColor hsv = {0}; rgb2hsv(&rgb, &hsv);
    furi_check(hsv.h == 0U && hsv.s == 0U && hsv.v == 96U);
    return 0;
}
