# Batch 074 novelty card

- `b074_test_color_palette_classifier_01` — nearest selected examples are the direct RGB/HSV conversion and quantization checks in B002/B004/B006. This app uses `rgb2hsv` as an input to an offline palette-classification workflow: circular hue distance maps near-primary swatches to fixed categories, saturation/value route achromatic or black samples to Neutral, and a non-anchor hue falls through to Other. The red test crosses the 255-to-0 hue boundary. It is a coherent application outcome, not another per-color conversion assertion or changed constant.
