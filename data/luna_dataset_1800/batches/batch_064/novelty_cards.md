# Batch 064 novelty cards

## b064_test_manchester_decode_trace_01
- Closest selected examples: `b007_test_manchester_04` exercises one decoder transition for each output bit; `b013_test_manchester_01` exercises explicit reset behavior.
- New behavior: feed a five-event synthetic trace containing a non-emitting prefix followed by four stateful events; collect only emitted symbols and verify the complete decoded sequence `1,0,1,0` and final state.
- Why distinct: an end-to-end decoder trace and output collection, rather than isolated one-step transition assertions or encoder behavior.

## b064_test_manchester_invalid_transition_recovery_01
- Closest selected example: `b013_test_manchester_01` explicit reset/no-emission.
- New behavior: trigger the decoder's same-state invalid-event path, ensure the data output sentinel is preserved while the state returns to Mid1, then verify decoding resumes on the next event.
- Why distinct: tests implicit malformed-transition recovery and output-write boundary, not the explicit Reset event.
