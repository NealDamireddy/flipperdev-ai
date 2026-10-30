# Batch 074 author report

One TEST example was authored in registered family `scale_color_conversion`, using the pinned GPL-3.0 `colors.h` and `colors.c` at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Source blob and SHA-256 bindings are in the RawCandidateSeed.

The app classifies five fixed synthetic RGB palette entries using the actual `rgb2hsv` source. The independent oracle evaluated the source's integer arithmetic separately: near-red wraps to hue 252 (circular distance 4 from red anchor 0), near-green is hue 81, near-blue hue 175, gray is achromatic, and orange is 21 units from its nearest anchor and therefore outside threshold 12. The exact app compiled and ran against the actual pinned `colors.c` with only Furi assert/UNUSED macros shimmed; evidence is `data/luna_dataset_1800/host_oracle_trial/batch074_colors/run1/report.json`. No device or SDK build claim is made.

`RawCandidateSeed.model_validate` passed using repository `.venv/bin/python`. One substantive card was retained; no extra hue constants were added as padding.
