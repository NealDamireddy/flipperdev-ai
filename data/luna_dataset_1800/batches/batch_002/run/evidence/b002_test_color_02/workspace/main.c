#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_02_main(void* context) {
    UNUSED(context);
    const HsvColor hsv={.h=43U,.s=255U,.v=200U}; RgbColor rgb={0}; hsv2rgb(&hsv,&rgb); furi_check(rgb.r==200U && rgb.g==200U && rgb.b==0U);
    return 0;
}
