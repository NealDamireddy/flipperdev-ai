#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_04_main(void* context) {
    UNUSED(context);
    const RgbColor rgb={.r=0U,.g=0U,.b=0U}; HsvColor hsv={0}; rgb2hsv(&rgb,&hsv); furi_check(hsv.h==0U && hsv.s==0U && hsv.v==0U);
    return 0;
}
