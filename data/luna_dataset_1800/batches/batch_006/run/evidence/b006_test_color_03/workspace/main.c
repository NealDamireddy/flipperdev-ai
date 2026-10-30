#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b006_test_color_03_main(void* context) {
    UNUSED(context);
    RgbColor rgb = {.r = 200U, .g = 40U, .b = 100U}; HsvColor hsv = {0}; rgb2hsv(&rgb, &hsv);
    furi_check(hsv.h == 240U && hsv.s == 204U && hsv.v == 200U);
    return 0;
}
