# Batch 055 novelty cards

Compared against the latest selected TEST export (`export_curated_018_r2`), all accepted B014 memory Format rows, and pending B047's hex-packet round trip. Current coverage includes header/version reads, strict and non-strict key search, duplicate keys and updates, arrays, comments, append positioning, and read recovery. B047 covers binary hex followed by a uint32 record.

| Candidate | New workflow | Nearest existing cases |
|---|---|---|
| `b055_test_format_version_migration_01` | Parse exactly two schema versions, supply defaults for fields absent in v1, stage and validate results before publication, and preserve output on invalid v2. | B014 header read/write tests one format header and sequential field behavior but not version branching, migration defaults, or staged output commit. |
| `b055_test_format_profile_edit_01` | Validate both proposed values before making either in-memory Format update; prove a bad second field leaves the original pair unchanged, then commit and reread a valid pair. | B011 updates a single key and B014 updates one duplicate key/deletes a key; neither covers prevalidation of a multi-field edit. |

The profile edit promises only validation-failure atomicity. It does not claim rollback after a FlipperFormat write operation fails. No filesystem/storage APIs or string transformation APIs are used.
