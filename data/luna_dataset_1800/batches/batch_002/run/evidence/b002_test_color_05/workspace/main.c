#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b002_test_color_05_main(void* context) {
    UNUSED(context);
    const RgbColor rgb={.r=40U,.g=200U,.b=40U}; HsvColor hsv={0}; rgb2hsv(&rgb,&hsv); furi_check(hsv.h==85U && hsv.s==204U && hsv.v==200U);
    return 0;
}
