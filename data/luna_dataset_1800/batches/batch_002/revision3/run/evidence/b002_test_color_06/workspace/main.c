#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_06_main(void* context) {
    UNUSED(context);
    const RgbColor rgb={.r=50U,.g=50U,.b=200U}; HsvColor hsv={0}; rgb2hsv(&rgb,&hsv); furi_check(hsv.h==171U && hsv.s==191U && hsv.v==200U);
    return 0;
}
