#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b004_test_color_01_main(void* context) {
    UNUSED(context);
    const RgbColor a={.r=12U,.g=34U,.b=56U},same={.r=12U,.g=34U,.b=56U},different={.r=12U,.g=34U,.b=57U}; furi_check(rgbcmp(&a,&same)==0); furi_check(rgbcmp(&a,&different)!=0);
    return 0;
}
