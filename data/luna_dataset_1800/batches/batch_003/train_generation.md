# Batch 003 train compiler-repair candidates

Generated 25 native Luna-authored repair candidates, one for every accepted training row in `batch_001/run/release/train.jsonl`. Each candidate retains the accepted parent’s complete `exact_answer_files`, source paths, pin, license and hashes. Its `initial_broken_files` contains the same full C file with exactly one targeted SDK API/signature/constant error. Candidate IDs follow `b003_train_repair_<parent_candidate_id>`; parent lineage and the selected transformation are recorded at the row level.

The repair prompt requests the complete corrected C source and `application.fam`, while preserving the existing checks, behavior and cleanup. The answer reuses the accepted parent source verbatim. No arbitrary truncation, missing punctuation, or unrelated edits were introduced.

## Parent mapping and intended compiler failure

| Parent candidate | Injected compiler issue |
|---|---|
| `b001_train_crc_01` | Undefined CRC check constant |
| `b001_train_crc_02` | Non-exported buffer update function name |
| `b001_train_crc_03` | Extra argument to buffer calculator |
| `b001_train_crc_04` | Non-exported CRC bytes function name |
| `b001_train_crc_05` | Extra callback argument to buffer calculator |
| `b001_train_hex_01` | Non-exported hex conversion function name |
| `b001_train_hex_02` | Missing output pointer argument |
| `b001_train_hex_03` | Extra length argument to byte parser |
| `b001_train_hex_04` | Non-exported endian-specific conversion function |
| `b001_train_hex_05` | Missing output length argument |
| `b001_train_hex_06` | Non-exported hex formatting function name |
| `b001_train_mtx_01` | Undefined mutex type enumerator |
| `b001_train_mtx_02` | Extra argument to mutex acquire |
| `b001_train_mtx_03` | Non-exported mutex owner function name |
| `b001_train_str_01` | Non-exported formatted allocation function name |
| `b001_train_str_03` | Extra argument to suffix predicate |
| `b001_train_str_04` | Undefined string search sentinel |
| `b001_train_str_05` | Missing replacement argument |
| `b001_train_str_06` | Non-exported string exchange function name |
| `b001_train_var_01` | Non-exported unsigned varint encoding function name |
| `b001_train_var_02` | Extra length argument to unsigned pack function |
| `b001_train_var_03` | Extra length argument to signed pack function |
| `b001_train_var_04` | Non-exported unsigned decoder function name |
| `b001_train_var_05` | Non-exported signed encoding function name |
| `b001_train_var_06` | Missing input-size argument to unpack function |

Provenance was inherited from each accepted parent and remains pinned to Momentum Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322` under GPL-3.0. Correct declarations and exported function names were checked in the assigned family headers and `Momentum-Firmware/targets/f7/api_symbols.csv`. The broken versions were not compiled, as requested; the reviewer must confirm each initial file fails and each restored answer passes a fresh build.

Author task: `/root/luna_production_train`. Generator session ID: `01a1894c-a0f5-72f0-a65a-ce26afdba55a` (`CODEX_THREAD_ID`).

## Revision 2 packaging correction

The original `train_candidates.jsonl` remains unchanged as raw evidence. `train_candidates_revision2.jsonl` adds the exact correct `application.fam` alongside the existing full broken C source in every `initial_broken_files` map. The C defect and answer files are unchanged. This gives the verifier the complete app manifest needed to attempt the initial broken build. The scratch generator now includes both files and preflight-checks that each repair input contains its `.fam` and `.c`. Structural validation passed; no compilation was run while verification was active.
