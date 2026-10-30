# Public source intake v1

This is a small, provenance-preserving discovery intake for Flipper Zero and Momentum application development. It contains ten bounded text files (all below 256 KiB) from three Git repositories, plus two browsed documentation sources retained as discovery-only metadata. This is not a training or RAG corpus: every record remains `quarantined_pending_verification` or `discovery_only` and must receive a separate review before admission.

## Sources

1. [Flipper Zero Developer Docs: JavaScript](https://developer.flipper.net/flipperzero/doxygen/js.html) — official documentation introducing the built-in mJS runtime and modules. Useful for identifying JS app concepts and API topics. Metadata only: no page text was downloaded because no applicable content license was verified. Status: `discovery_only`.
2. [Official Flipper Zero firmware repository](https://github.com/flipperdevices/flipperzero-firmware) — official app directory overview, first C and JavaScript app guides, and the exact repository `LICENSE`, all pinned to commit `66613d2b46e4aa533aeaf8181d2a1e6566616a4e`. Useful for application structure, basic build/deploy workflow, and safe starter patterns. Repository metadata reports GPL-3.0; the exact `LICENSE` file is retained as evidence. Status: `quarantined_pending_verification`.
3. [Momentum Firmware repository](https://github.com/Next-Flip/Momentum-Firmware) — README and exact `LICENSE`, pinned to commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Useful for understanding Momentum-specific build/launch commands and divergence from official firmware. Repository metadata reports GPL-3.0. Status: `quarantined_pending_verification`.
4. [Momentum Firmware Wiki](https://github.com/Next-Flip/Momentum-Firmware/wiki) — primary project documentation covering setup and device customization. Useful for Momentum-specific context. Wiki licensing and page revision were not verified, so no page content was ingested. Status: `discovery_only`.
5. [Flipper Zero Game Engine Example](https://github.com/flipperdevices/flipperzero-game-engine-example) — official benign game application example repository, pinned to commit `8ee1e77674b738fcf09478d9947b37f2153ac07f`. README, exact `LICENSE`, `application.fam`, and `game.c` retained. Repository metadata reports GPL-3.0. Useful as a compact benign app example; the game-engine dependency and target SDK compatibility remain to be checked. Status: `quarantined_pending_verification`.

`raw/` contains only the ten files listed in `sources.jsonl`. Each record includes its exact retrieval URL, SHA-256 digest, byte count, repository commit where applicable, license evidence, topics, compatibility caveats, and status. Retrieval time is recorded in UTC in the manifest.

## Admission criteria

Before any item is admitted to training or RAG, a reviewer should:

- Verify license applicability for the precise file and its dependencies, then approve the intended use; repository-level license metadata alone is not a legal conclusion.
- Confirm source and commit provenance, content integrity, duplication, quality, and whether examples are still current for the target firmware/SDK.
- Strip or separately validate generated, binary, secret, user data, and unsafe operational material; review code and docs as untrusted input.
- Preserve attribution and license notices as required by the applicable license and dataset policy.
- Check every candidate against existing held-out family exclusions. The exact held-out family list in `data/pilot_dry_run/dry_run_report.json` was checked: `eval_family_furi_stream_buffer`, `eval_family_gui_dialog_ex`, `eval_family_notification_vibro_led`, `eval_family_storage_dir_walk_repair`, `eval_family_storage_file_io`, `m1_smoke_example_view_dispatcher`, and `m3_demo_periodic_tick_and_stopwatch`. Compared with source paths recorded for the held-out candidates in `data/pilot_dry_run/candidates.jsonl` and `rejected.jsonl`, there were no exact path overlaps. The available held-out candidate records did not enumerate examples for every listed family, so this is a bounded path check, not a semantic non-overlap guarantee. The official firmware `applications/ReadMe.md` has low-specificity text matches `Vibro` and `notification` to the notification/vibro held-out task; it does not contain the exact held-out APIs `NotificationApp`, `RECORD_NOTIFICATION`, `notification_message_block`, `sequence_single_vibro`, or `leak_vibro_app`. One non-held-out corpus duplicate was found: `documentation/app_dev/app_dev_your_first_app_in_c.md` already exists at the same pinned commit as `ofw@66613d2b:documentation/app_dev/app_dev_your_first_app_in_c.md`.
- Keep discovery-only sources excluded until their content license and exact version are established.

Public availability is not permission to reuse. This manifest records evidence and candidate utility; it does not assert legal certainty, training suitability, or compatibility across firmware builds.
