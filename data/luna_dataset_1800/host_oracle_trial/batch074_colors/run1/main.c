#include <furi.h>
#include <lib/toolbox/colors.h>
#include <stdint.h>

typedef enum {
    PaletteRed,
    PaletteGreen,
    PaletteBlue,
    PaletteNeutral,
    PaletteOther,
} PaletteClass;

static PaletteClass classify_swatch(const RgbColor* rgb) {
    HsvColor hsv = {0};
    rgb2hsv(rgb, &hsv);
    if(hsv.v == 0U || hsv.s < 64U) {
        return PaletteNeutral;
    }
    static const uint8_t anchors[3] = {0U, 85U, 171U};
    static const PaletteClass labels[3] = {PaletteRed, PaletteGreen, PaletteBlue};
    uint16_t best_distance = 256U;
    PaletteClass best_class = PaletteOther;
    for(size_t index = 0U; index < 3U; index++) {
        uint16_t distance = anchors[index] > hsv.h ?
                                (uint16_t)(anchors[index] - hsv.h) :
                                (uint16_t)(hsv.h - anchors[index]);
        if(distance > 128U) {
            distance = (uint16_t)(256U - distance);
        }
        if(distance < best_distance) {
            best_distance = distance;
            best_class = labels[index];
        }
    }
    return best_distance <= 12U ? best_class : PaletteOther;
}

int32_t b074_test_color_palette_classifier_01_app(void* context) {
    (void)context;
    static const RgbColor swatches[5] = {
        {.r = 200U, .g = 0U, .b = 20U},
        {.r = 20U, .g = 200U, .b = 0U},
        {.r = 20U, .g = 0U, .b = 200U},
        {.r = 80U, .g = 80U, .b = 80U},
        {.r = 200U, .g = 100U, .b = 0U},
    };
    static const PaletteClass expected[5] = {
        PaletteRed, PaletteGreen, PaletteBlue, PaletteNeutral, PaletteOther,
    };
    for(size_t index = 0U; index < 5U; index++) {
        furi_check(classify_swatch(&swatches[index]) == expected[index]);
    }
    HsvColor wrap_red = {0};
    rgb2hsv(&swatches[0], &wrap_red);
    furi_check(wrap_red.h == 252U);
    return 0;
}
