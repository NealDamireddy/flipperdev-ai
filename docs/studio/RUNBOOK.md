# Studio prompt-to-device workflow

Use the existing one-epoch Flipper fine-tune unchanged. The default runtime has no Codex requirement. Current UI is the existing local browser application; source and durable JSON evidence remain on disk.

## Start locally

Install both root and `hardware/` Python projects in their own environments. Provision the pinned SDKs using their existing guides. For the connected Official device:

```sh
export FLIPPER_OFFICIAL_UFBT_STATE_DIR=/absolute/path/to/provisioned/official/ufbt
export FLIPPER_INFERENCE_BASE_URL=http://127.0.0.1:8766/v1
export FLIPPER_INFERENCE_MODEL_ID=flipper-tuned
.venv/bin/python -m flipperdev.studio.server --port 8790 --state .local/studio
```

This does not start cloud resources. Use an existing inference endpoint or explicitly start a capped session. `FLIPPER_INFERENCE_API_KEY_ENV` names an environment variable holding a key; do not put secrets in URLs. `FLIPPER_INFERENCE_QWEN=false` disables Qwen-specific generation settings for a replacement model. The hardware provider currently includes Qwen thinking-disable settings; changing model families may require provider configuration testing.

Submit requirements, select the correct firmware target, and leave optional Codex assistance unchecked. Source generation uses the model, existing retrieval tools and uFBT controller. Source, traces, compiler output and FAP downloads appear in the run. Build/static success is not device success.

## Automatic verification and source repair

Open **Automatic hardware verification and repair** before submitting a job. Select Official 1.5.1, supply the absolute path to a trusted baseline for this application, set the repair budgets, and enable execution on the connected Flipper. Studio freezes the baseline when the job is submitted. After successful compilation/static checks, the same background worker prepares the handoff and invokes the hardware supervisor. The browser can disconnect without stopping the job.

If actual device observations identify an implementation defect, the configured model receives that evidence and the original requirements. It repairs a separate source revision through the existing RAG/compiler controller. The system recompiles and tests the exact new FAP against the originally approved contract. Assertions, expected values and acceptance bindings are not regenerated. Transport failures, incomplete evidence, contract changes, hash mismatches, repeated failures, unchanged source, cancellation and budget exhaustion stop the loop without a success claim.

Repair policy allows at most three repairs. Time and estimated-cost limits apply to the hardware/repair phase; initial generation has its existing coding-agent turn/token limits. The hardware/repair token account includes recorded initial generation/planning usage and meters subsequent coding and hardware model requests. A zero hourly rate means cost is **unknown**, not free or capped. An already submitted inference request may finish after cancellation; Studio admits no further calls. Cancellation during device operations may require inspection of the durable hardware job and cleanup before resuming.

The source browser, source ZIP, run report and FAP download select the successful repaired revision when one exists. Attempt directories retain the earlier sources, failure evidence, compiler results and hardware receipts. **Partially verified** is the expected result when the frozen hardware contract passes but full natural-language compliance remains unestablished. A clean callback diagnostic means no known blocking calls were found; it is not a timing proof.

## Verify an existing generated application

After a successful Official build, enter the absolute path to a trusted version-1 hardware baseline matching the application requirements. Preparation validates the baseline, SDK/source freshness and FAP hash, freezes an exact artifact, and performs no device operations. Review the request, confirm hardware execution, then select Run hardware verification. Keep the inference service running through review and evidence interpretation.

The counter E2E uses `examples/integration/counter/baseline.verify.json` and the exact eight-cell geometry in its companion task. This baseline must not be reused for arbitrary apps. Other applications require matching trusted assertions.

Hardware results are separate from coding results under `runs/ID/verification/`. Initial scoped PASS requires supervisor, test and acceptance PASS with the exact artifact binding. A repaired artifact can receive a scoped deterministic hardware-contract pass; this does not claim a fresh model evidence review. A crash is shown as INTERRUPTED; inspect the durable supervisor before explicit CLI resume. Browser reconnection is automatic; interrupted hardware execution is deliberately not restarted automatically.

## Evidence and limits

See [the autonomous milestone report](AUTONOMOUS_MILESTONE.md) for current validation and limits. Offline replay and SDK compilation do not substitute for live inference or physical testing. The prior recorded counter PASS used the tuned model for coding but Codex for hardware review. Fresh tuned-only execution and physical repair validation require a new approved inference session.

New hardware providers use strict response schemas and deterministic downstream validation. Same-model fresh review contexts reduce shared transcript influence but are not independent-model review. The local server is loopback-only with token/Origin protections; it is not a multiuser public deployment. Browser UI automation was unavailable in this session; the real JavaScript DOM regression and API tests were run.
