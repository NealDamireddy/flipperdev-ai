#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>


int32_t b007_test_heatshrink_03_main(void* context) {
    UNUSED(context);
    CompressIcon* icon = compress_icon_alloc(16U); furi_check(icon);
    const uint8_t encoded_icon[] = {0U, 0x31U, 0x32U, 0x33U}; uint8_t* output = NULL;
    compress_icon_decode(icon, encoded_icon, &output);
    furi_check(output == &encoded_icon[1] && output[0] == 0x31U && output[2] == 0x33U); compress_icon_free(icon);
    return 0;
}
