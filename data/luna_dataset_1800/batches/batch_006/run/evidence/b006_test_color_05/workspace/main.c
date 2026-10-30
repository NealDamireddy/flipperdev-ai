#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b006_test_color_05_main(void* context) {
    UNUSED(context);
    HsvColor hsv = {.h = 77U, .s = 200U, .v = 0U}; RgbColor rgb = {0}; hsv2rgb(&hsv, &rgb);
    furi_check(rgb.r == 0U && rgb.g == 0U && rgb.b == 0U);
    return 0;
}
