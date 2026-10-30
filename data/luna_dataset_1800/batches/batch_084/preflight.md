# B084 model-oracle preflight

- Histogram width-4 counts independently grouped from fixture: `[-16,-12):1, [-12,-8):2, [-8,-4):3, [-4,0):3, [0,4):4, [4,8):4, [8,12):4, [12,16):3` (sum 24). Coarse `[0,16)` contains 18; refining to `[0,4)` yields 4. Watch mask maps width-8/16 selections to all constituent width-4 bins.
- Byte editor oracle: cursor nibble 3 edits byte 1 low nibble from `1` to `2`; valid commit publishes `0x22`. Cursor 12 edits byte 6 high nibble; nonzero value violates reserved-bit rule and leaves committed byte `0x05`. Short Back restores draft from committed data. Header mismatch also blocks commit.
- Schema validation and pinned source hash verification are performed before handoff. These are model-level fixed-fixture checks, not a GUI or device simulation.
