#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b006_test_color_02_main(void* context) {
    UNUSED(context);
    HsvColor hsv = {.h = 172U, .s = 255U, .v = 200U}; RgbColor rgb = {0}; hsv2rgb(&hsv, &rgb);
    furi_check(rgb.r == 0U && rgb.g == 0U && rgb.b == 200U);
    return 0;
}
