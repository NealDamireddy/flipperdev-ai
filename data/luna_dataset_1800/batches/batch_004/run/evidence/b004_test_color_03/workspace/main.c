#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b004_test_color_03_main(void* context) {
    UNUSED(context);
    const HsvColor input={.h=86U,.s=255U,.v=128U}; RgbColor rgb={0}; HsvColor output={0}; hsv2rgb(&input,&rgb); furi_check(rgb.r==0U && rgb.g==128U && rgb.b==0U); rgb2hsv(&rgb,&output); furi_check(output.h==85U && output.s==255U && output.v==128U);
    return 0;
}
