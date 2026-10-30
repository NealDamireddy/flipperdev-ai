# Batch 071 authoring report

Candidate JSONL SHA-256: `94acfc90a2c02743a51159c534f8b33f0debd08dc9cce24406ab8adc0d69b1ac`.

## Novelty cards

1. `b071_train_extend_semver_compatibility_window` extends component-wise version comparison with strict compatibility windows: exactly one lower and upper constraint, open/closed boundaries, and malformed/equal/reversed bound handling. This differs from B022's simple version ordering and supplies a usable firmware selection result.
2. `b071_train_extend_percent_encode_component` complements B065's percent decoder with the reverse bytewise URI-component transformation. The unreserved set, uppercase escapes, reserved plus/slash behavior, UTF-8 byte encoding, and exact 192-byte capacity are explicit and checked by round-trip.
3. `b071_train_extend_crc_binary_checkpoint_record` extends the accepted text-log CRC check to a fixed binary telemetry record with embedded NUL bytes, an independently known prefix checkpoint, and an independently known whole-record CRC. It checks the source API's seeded continuation behavior with actual pinned code, not self-equality alone.

Rejected overlaps: I did not repeat B065's quoted CSV, percent decoder, or stable dedup; B067's interval merge, log filtering, or escaped overlay; or B069's decimal Q8, robust median, or profile slug.

## Provenance and verification

All rows are TRAIN and retain the accepted parents' app/FAM files, source paths and GPL-3.0 pinned metadata at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Native author metadata: gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Schema validation passed 3/3. Exact parent/extension pairs passed pinned-source host execution 6/6.

- Semver range report: `data/luna_dataset_1800/host_oracle_trial/b071_semver_range_pair_r4/report.json` SHA-256 `25f314be683e80b336ccca4dba8423bc28e268bcfc721bbcf620e7633e2b3cd7`.
- Percent encode report: `data/luna_dataset_1800/host_oracle_trial/b071_percent_encode_pair_r4/report.json` SHA-256 `6ff28f4d3032bb38d22f729097eb72f2115651b8ec773f6da04417f13451fedc`.
- Binary CRC report: `data/luna_dataset_1800/host_oracle_trial/b071_crc_checkpoint_pair_r4/report.json` SHA-256 `d604d04941a3e19ca9ce3ab5caaf34f92edcef44111057b5041c81f8172a5b1b`.

No SDK build or device behavior is claimed.
