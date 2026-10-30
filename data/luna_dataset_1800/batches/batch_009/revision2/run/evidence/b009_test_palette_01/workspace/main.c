#include <furi.h>
#include <furi/core/event_flag.h>
#include <lib/toolbox/colors.h>


int32_t b009_test_palette_01_main(void* context) {
    UNUSED(context);
    const uint32_t PROFILE = 1U, SAMPLE = 2U, RENDERED = 4U; FuriEventFlag* flags = furi_event_flag_alloc(); furi_check(flags);
    furi_check(furi_event_flag_set(flags, PROFILE | SAMPLE) == (PROFILE | SAMPLE));
    furi_check(furi_event_flag_wait(flags, PROFILE | SAMPLE, FuriFlagWaitAll | FuriFlagNoClear, 0U) == (PROFILE | SAMPLE));
    HsvColor hsv = {.h = 129U, .s = 255U, .v = 200U}; RgbColor actual = {0}, expected = {.r = 0U, .g = 199U, .b = 200U}; hsv2rgb(&hsv, &actual);
    furi_check(rgbcmp(&actual, &expected) == 0); furi_check(furi_event_flag_set(flags, RENDERED) == (PROFILE | SAMPLE | RENDERED));
    furi_check(furi_event_flag_wait(flags, RENDERED, FuriFlagWaitAny | FuriFlagNoClear, 0U) == (PROFILE | SAMPLE | RENDERED)); furi_event_flag_free(flags);
    return 0;
}
