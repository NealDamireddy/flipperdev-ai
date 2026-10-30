#include <furi.h>
#include <lib/toolbox/colors.h>

int32_t b004_test_color_02_main(void* context) {
    UNUSED(context);
    const HsvColor a={.h=85U,.s=190U,.v=200U},same={.h=85U,.s=190U,.v=200U},different={.h=85U,.s=191U,.v=200U}; furi_check(hsvcmp(&a,&same)==0); furi_check(hsvcmp(&a,&different)!=0);
    return 0;
}
