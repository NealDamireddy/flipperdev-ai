#include <furi.h>
#include <furi/core/event_flag.h>
#include <lib/toolbox/colors.h>

int32_t b006_test_comp_01_main(void* context) {
    UNUSED(context);
    const uint32_t PROFILE = 1U, SAMPLE = 2U, CONVERTED = 4U;
    FuriEventFlag* gate = furi_event_flag_alloc(); furi_check(gate);
    furi_check(furi_event_flag_set(gate, PROFILE | SAMPLE) == (PROFILE | SAMPLE));
    uint32_t ready = furi_event_flag_wait(gate, PROFILE | SAMPLE, FuriFlagWaitAll | FuriFlagNoClear, 0U);
    furi_check(ready == (PROFILE | SAMPLE));
    RgbColor rgb = {.r = 200U, .g = 40U, .b = 100U}; HsvColor hsv = {0}; rgb2hsv(&rgb, &hsv);
    furi_check(hsv.h == 240U && hsv.s == 204U && hsv.v == 200U);
    furi_check(furi_event_flag_set(gate, CONVERTED) == (PROFILE | SAMPLE | CONVERTED));
    uint32_t done = furi_event_flag_wait(gate, CONVERTED, FuriFlagWaitAny | FuriFlagNoClear, 0U);
    furi_check(done == (PROFILE | SAMPLE | CONVERTED)); furi_event_flag_free(gate);
    return 0;
}
