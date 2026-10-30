#include <furi.h>
#include <furi/core/event_flag.h>
#include <lib/toolbox/colors.h>


int32_t b009_test_palette_03_main(void* context) {
    UNUSED(context);
    const uint32_t RED_SAMPLE = 1U, GREEN_SAMPLE = 2U, CALIBRATED = 4U; FuriEventFlag* flags = furi_event_flag_alloc(); furi_check(flags);
    furi_check(furi_event_flag_set(flags, RED_SAMPLE | GREEN_SAMPLE | CALIBRATED) == (RED_SAMPLE | GREEN_SAMPLE | CALIBRATED));
    uint32_t snapshot = furi_event_flag_wait(flags, RED_SAMPLE | GREEN_SAMPLE, FuriFlagWaitAny, 0U); furi_check(snapshot == (RED_SAMPLE | GREEN_SAMPLE | CALIBRATED));
    RgbColor red_rgb = {.r = 200U, .g = 40U, .b = 100U}, green_rgb = {.r = 40U, .g = 200U, .b = 100U};
    HsvColor red_hsv = {0}, green_hsv = {0}; rgb2hsv(&red_rgb, &red_hsv); rgb2hsv(&green_rgb, &green_hsv);
    HsvColor red_expected = {.h = 240U, .s = 204U, .v = 200U}, green_expected = {.h = 101U, .s = 204U, .v = 200U};
    furi_check(hsvcmp(&red_hsv, &red_expected) == 0 && hsvcmp(&green_hsv, &green_expected) == 0);
    furi_check(furi_event_flag_get(flags) == CALIBRATED); furi_event_flag_free(flags);
    return 0;
}
