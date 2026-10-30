# Batch 045 holdout generation

Authored two test-only cases for the registered `scale_offline_infrared_encoder_decoder` family. Both use fixed local timing fixtures and only the public `infrared.h` API. The first replaces an in-progress NEC encoding with a complete SIRC frame and checks the independently fixed SIRC timing trace, a lifecycle transition not covered by the accepted after-Done protocol switch. The second streams separate NEC and SIRC fixtures through the same decoder without an explicit reset, copies the NEC handler-owned result before the next API operation, and retrieves SIRC through its variable-length readiness boundary.

All target source paths are pinned Momentum-Firmware GPL-3.0 at `d3f89dfe2ef6b01839201598e9be1590cba80322`; per-file SHA-256 and Git blob IDs are embedded in each seed. No firmware sources were edited. No SDK build, device run, or external model was used. Independent SDK/source review and exact-source host execution remain pending.

Actual-source host execution passed 2/2 exact candidate applications (report SHA-256 `006699de19c4739848f6d424b57a8398bc0cfc794472eb863e4d42d4e5c0facf`). RawCandidateSeed and full manifest hash/blob/license verification passed 2/2. Candidate JSONL SHA-256: `4a9c05350e18862dca46927b4239cba3ffc74c6f623057586e9b72176109bdfc`. Independent SDK/source review is pending.
