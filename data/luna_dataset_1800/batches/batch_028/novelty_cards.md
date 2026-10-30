# Batch 028 novelty card (checked against current selected export: 378 accepted)

| Candidate | Closest accepted row | New behavior |
|---|---|---|
| `array_01` keyed sensor calibration lookup | `b024_train_array_04` sorts thresholds and chooses a value band | Build a fixed channel-to-calibration table, locate an exact channel key, and apply a Q8 gain plus offset. Unknown channel lookup returns failure without overwriting the previously published converted value; this is keyed transform lookup, not sorted range classification. |

The accepted train set has no prior SimpleArray keyed calibration conversion. Batch024 already covers windows, deep ownership snapshots, buffer reset/reuse, and sorted thresholds; this row adds a separate keyed measurement conversion behavior.
