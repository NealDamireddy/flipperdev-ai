# Batch 070 novelty card

- `b070_val_bitbuffer_flag_unstuff_01` — nearest selected BitBuffer cases: `b066_val_bitbuffer_tagged_packet_atomic_01` (length-prefixed bit-field validation) and `b015_val_bitbuffer_*` (parity/frame checks). This card parses a fixed LSB-first delimited wire trace, removes a stuffed zero after a run of five one bits, and checks exact logical output length plus both framing delimiters. The unstuffing/control-flow behavior and independent packed trace are new; this is not a width or fixture-value substitution.
- NFC reset-to-default profile was excluded: reset-only 3B behavior had insufficient separation from the already-reviewed 3B/15693 lifecycle-copy/reset cards and its protocol metadata is otherwise not publicly settable.
