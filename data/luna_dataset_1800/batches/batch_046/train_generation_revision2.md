# Batch 046 revision 2

Revision 2 preserves both candidate IDs, prompts, parents, and all other C behavior from the original candidate file. It fixes the trace summary's target format by including `<inttypes.h>` and using `PRId32` for `int32_t mean`; the target compiler defines `int32_t` as `long`, so `%d` was not type-correct there.

Candidate JSONL SHA-256: `8dafd6e2782c541a9bfa49603a10798afe9ffe7716100bfdbfe1f45ab86b0467`. Both rows passed `RawCandidateSeed.model_validate`. Their full parent FAM/C inputs exactly match currently selected accepted parent rows. The hex editor additionally rejects a draft that exceeded the fixed buffer, so Enter cannot commit a valid-looking prefix after overflow.

Selected export at revision preparation: `export_auto_137c1106dbcc0b56`, 461 accepted, manifest SHA-256 `70db92531df3bead90bd807cd4ffc7d94da1430a8ba397f8b89d196f42b38f2b`. Both parent answers remain unchanged from the originals identified in `novelty_cards.md`. No host GUI simulation or SDK build was run by the author; reviewer owns the fresh SDK gate.
