# Batch 022 TRAIN authoring report

Authored eight complete source-grounded applications across registered train-only pure-memory families. Novelty cards in `novelty_cards.md` compare each behavior with its nearest selected-export example and name the algorithmic difference. The authored programs cover strict IPv4 parsing, numeric version tuple comparison, bounded timecode conversion, order-independent atomic option parsing, RGB analysis, signed 24-bit sensor decoding, MAC canonicalization, and cumulative signed-varint reconstruction.

Every candidate seed passed `RawCandidateSeed` validation and frozen registry family/split/source checks. The actual pinned-source host runner passed all eight applications. This host execution does not establish firmware SDK or device behavior; independent reviewer SDK verification remains required. No SDK build, firmware edit, or external model call was used. Generator session ID was observed from `CODEX_THREAD_ID`.

Candidate file SHA-256: `e89a99d4a7acf477f2b348cdea22e451a692dad772deca831e448b373e386b2f`. Detailed source, registry, and host report hashes are in `train_scratch/evidence.json`.
