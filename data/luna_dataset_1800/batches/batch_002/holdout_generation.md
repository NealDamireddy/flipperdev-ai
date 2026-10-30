# Batch 002 holdout generation

Authored natively with gpt-6-luna, medium effort, using the registered session ID `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. No teacher/model API was used. This file contains six validation candidates in frozen family `scale_bit_buffer` and six test candidates in frozen family `scale_color_conversion`. Registry families, source sets, and split assignments were preserved.

Each row includes a unique ID and scenario, provenance-bearing seed, standalone-app prompt and rationale, exact `main.c` and `application.fam`, and the requested split. Entry points have signature `int32_t(void*)`; allocated buffers are reset before reads/bitwise updates where needed and freed. The app checks are deterministic and use no GUI, tasks, waits, or timing assumptions.

## Provenance

All rows use pinned Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, license GPL-3.0, pin version 1, bucket B, task category `furi_hal_api_usage`. The exact source paths, Git blob IDs, and SHA-256 values are recorded in each row and were checked against the pinned checkout.

- Bit buffer: `lib/toolbox/bit_buffer.h`, `lib/toolbox/bit_buffer.c`.
- Color conversion: `lib/toolbox/colors.h`, `lib/toolbox/colors.c`.

The bit-buffer cases cover LSB-first bit append, crossing a byte boundary, partial-bit copies, unaligned reads across initialized adjacent bytes, bounded slice output, and parity serialization. Color cases use the implementation's byte-domain HSV and integer arithmetic: grayscale, hue sector boundary, final hue region, black early return, green-dominant conversion, and blue-dominant conversion. Expected output values are exact for the selected inputs; no floating-point tolerance is involved.

These are candidate seeds for independent review. No compile, self-acceptance, or upstream contribution was performed.
