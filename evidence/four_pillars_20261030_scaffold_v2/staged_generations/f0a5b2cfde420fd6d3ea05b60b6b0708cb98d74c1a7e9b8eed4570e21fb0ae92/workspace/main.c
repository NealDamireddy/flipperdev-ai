#include <furi.h>
#include <furi/core/check.h>
#include <lib/color/color.h>

int32_t baseline_app(void* context) {
    (void)context;
    uint8_t r, g, b;
    color_hsv_to_rgb(197, 0, 73, &r, &g, &b);
    CHECK(r == 73);
    CHECK(g == 73);
    CHECK(b == 73);
    return 0;
}
