#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_03_main(void* context) {
    UNUSED(context);
    const HsvColor hsv={.h=255U,.s=255U,.v=255U}; RgbColor rgb={0}; hsv2rgb(&hsv,&rgb); furi_check(rgb.r==255U && rgb.g==0U && rgb.b==15U);
    return 0;
}
