#include <furi.h>
#include <furi/core/event_flag.h>
#include <lib/toolbox/colors.h>


int32_t b009_test_palette_02_main(void* context) {
    UNUSED(context);
    const uint32_t PROFILE = 1U, SAMPLE = 2U, UI_ACTIVE = 4U; FuriEventFlag* flags = furi_event_flag_alloc(); furi_check(flags);
    furi_check(furi_event_flag_set(flags, PROFILE | SAMPLE | UI_ACTIVE) == (PROFILE | SAMPLE | UI_ACTIVE));
    uint32_t ready = furi_event_flag_wait(flags, PROFILE | SAMPLE, FuriFlagWaitAny, 0U);
    furi_check((ready & (PROFILE | SAMPLE)) == (PROFILE | SAMPLE)); furi_check(furi_event_flag_get(flags) == UI_ACTIVE);
    RgbColor rgb = {.r = 40U, .g = 200U, .b = 100U}; HsvColor actual = {0}, expected = {.h = 101U, .s = 204U, .v = 200U}; rgb2hsv(&rgb, &actual);
    furi_check(hsvcmp(&actual, &expected) == 0); furi_event_flag_free(flags);
    return 0;
}
