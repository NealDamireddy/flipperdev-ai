#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b004_test_color_04_main(void* context) {
    UNUSED(context);
    const RgbColor rgb={.r=200U,.g=200U,.b=0U}; HsvColor hsv={0}; rgb2hsv(&rgb,&hsv); furi_check(hsv.h==43U && hsv.s==255U && hsv.v==200U);
    return 0;
}
