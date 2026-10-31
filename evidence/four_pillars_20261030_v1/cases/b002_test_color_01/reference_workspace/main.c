#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_01_main(void* context) {
    UNUSED(context);
    const HsvColor hsv={.h=197U,.s=0U,.v=73U}; RgbColor rgb={0}; hsv2rgb(&hsv,&rgb); furi_check(rgb.r==73U && rgb.g==73U && rgb.b==73U);
    return 0;
}
