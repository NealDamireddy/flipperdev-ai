#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b004_test_color_05_main(void* context) {
    UNUSED(context);
    const HsvColor hsv={.h=0U,.s=128U,.v=1U}; RgbColor rgb={0}; hsv2rgb(&hsv,&rgb); furi_check(rgb.r==1U && rgb.g==0U && rgb.b==0U);
    return 0;
}
