#include <furi.h>
#include <toolbox/colors.h>

int32_t baseline_app(void* context) {
    (void)context;
    HsvColor hsv = {197, 0, 73};
    RgbColor rgb = {0, 0, 0};
    hsv2rgb(&hsv, &rgb);
    furi_check(rgb.r == 73);
    furi_check(rgb.g == 73);
    furi_check(rgb.b == 73);
    return 0;
}
