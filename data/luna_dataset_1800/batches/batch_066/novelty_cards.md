# Batch 066 novelty cards

## b066_val_datetime_holiday_business_day_add_01
- Closest selected example: `b039_val_datetime_01` enumerates the next six business dates while skipping weekends.
- New behavior: add a fixed count of working days from a start date while skipping an explicit holiday list and preserving wall-clock time across New Year.
- Distinction: offset arithmetic with holidays, rather than emitting a business-date schedule.

## b066_val_datetime_window_intersection_01
- Closest selected examples: `b043_val_datetime_01` checks an inclusive timestamp range at `UINT32_MAX`; `b039_val_datetime_01` schedules filtered dates.
- New behavior: intersect two UTC windows while preserving endpoint inclusivity and distinguishing empty adjacency from a singleton intersection.
- Distinction: endpoint-aware interval algebra with a no-wrap maximum timestamp case.

## b066_val_bitbuffer_tagged_packet_atomic_01
- Closest selected examples: `b015_val_bit_02` reads fixed fields from a bit-packed telemetry frame; `b039_val_bitbuffer_02` extracts offset bytes.
- New behavior: a bounded application-level cursor reads a 5+3-bit tag/length header, validates declared payload extent, and publishes a staged record only on success.
- Distinction: variable-length record framing and transactional truncation rejection, with an explicit extra-capacity guard byte for the pinned accessor.

## b066_val_bitbuffer_nibble_patch_01
- Closest selected examples: `b015_val_bit_01` edits an MSB-first field with BitLib; `b006_val_bit_05` replaces a whole BitBuffer byte while preserving logical size.
- New behavior: patch a four-bit field in a byte through BitBuffer getters/setters, preserving untouched bit regions and rejecting an out-of-range value atomically.
- Distinction: byte-level API composition for an in-place packed-field update, rather than BitLib field extraction or full-byte replacement.
