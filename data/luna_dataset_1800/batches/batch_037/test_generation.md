# Batch 037 offline infrared holdout authoring

Authored seven TEST rows for the registered `scale_offline_infrared_encoder_decoder` family. Scenarios cover exact protocol metadata lookup/width validation, independent NEC encoding, same-handler NEC-to-SIRC reconfiguration, borrowed decoder message ownership, timeout-driven SIRC completion, NEC repeat semantics, and decoder reset between records. Each includes a complete `.fam` and C entry point. All apps stay offline and use fixed synthetic timing fixtures.

Pinned provenance is Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Every source path’s manifest blob SHA and SHA-256 were checked against the pinned corpus manifest. Generation metadata records native Luna session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`.

The isolated host probe compiled the actual pinned `lib/infrared/encoder_decoder` implementation with only host assertion/common-macro shims. It passed independently specified NEC and SIRC traces, decoding, repeat, metadata, and protocol-switch checks. Fixtures are based on NXP AN3053 sections 5.1 and 5.3. Probe report: `data/luna_dataset_1800/host_oracle_trial/infrared_support/report.json`. This probe is not a batch SDK build; no app build was run. Independent review is pending.

Candidate SHA-256: `130291ad758fbd83d9bb1405fff47922787f184dfe48fedbbc1f6ca2c31179e5`.
