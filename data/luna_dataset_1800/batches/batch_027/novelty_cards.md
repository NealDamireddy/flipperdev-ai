# Batch 027 novelty cards

Compared with the latest selected export `export_auto_80f0cb6fb7700dd4`, its accepted I2C tasks, and pending authored rows in batches 023 and 025.

| Planned candidate | Closest accepted examples | New state/ownership behavior |
|---|---|---|
| `b027_train_i2c_01` | `b020_train_i2c_02` (reversible whole-byte register update); accepted `b023_train_i2c_01` (masked one-register read-modify-write and compensation) | Stage a two-byte threshold pair in separate shadow registers, commit the pair through an explicit latch, and verify the active pair. The app commits only after both staging writes succeed; after an uncertain commit or failed readback it restages the saved pair, commits restoration, and verifies both bytes. This exercises a multi-register commit protocol and compensation state machine rather than a single-byte write or bitfield edit. |

Other registered families remain saturated or have no safe distinct behavior left under their review constraints. I am authoring this one bounded I2C workflow only.
