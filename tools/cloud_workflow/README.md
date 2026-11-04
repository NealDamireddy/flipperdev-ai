# Temporary cloud workflow test

`service.py` exposes a loopback Chat Completions gateway backed by the pinned
cloud checkpoint. IAM-authorized Cloud Storage objects carry requests to a Vertex
custom job running the actual vLLM HTTP server. This is a test endpoint, not a
public or permanently deployed production endpoint. Mailbox latency is included
in client timing; worker inference latency is recorded separately.

Set `FLIPPER_GCLOUD_BIN` to an authenticated `gcloud` binary if it is not on PATH.
Never copy tokens into this repository. The runner's Vertex service identity uses
its existing bucket access. A unique prefix isolates each run; request objects are
create-only. The local gateway binds only to `127.0.0.1`.

Before submission, run `service.py preflight --prefix UNIQUE_PREFIX --evidence DIR`.
It reads the authenticated Cloud Billing Catalog API and verifies the frozen
checkpoint manifest without creating cloud resources. `submit` rejects stale quotes,
repeated attempts, and allocation estimates exceeding the configured reserve.
Set `--prior-spend-usd` from the reconciled run ledger (default $8.41 for the
original evaluation). The gate reserves $0.50 below the $20 combined compute cap.
The final recovery job used prior spend $16.0171 and `--runtime-seconds 1800`.
`submit_intent.json` precedes the POST: an interrupted POST must be reconciled by
listing matching jobs, never automatically resubmitted.

The job has backend timeout `--runtime-seconds` (600–5,400) and retries disabled.
The supervisor stops 100 seconds before that limit; the serving lifecycle stops
300 seconds before it. Start `watchdog` immediately after submission; it cancels
30 seconds before the limit measured from submission. The
backend timeout remains effective if the local machine disconnects. Use `stop` as
soon as testing finishes, and verify the recorded job is terminal before reporting
cleanup. Model weights and evaluation evidence are preserved; GPU memory/runtime
are ephemeral. These controls bound runtime, not the final invoiced amount.

`run_test.py` runs the existing Flipper loop with the real endpoint, exact SDK
headers, lexical dependency retrieval, external behavioral drivers, and Astra via
the subscription adapter. It writes an immutable protocol before each run. Use a
new output directory for every baseline or intervention. `summarize.py` extracts
trace evidence; manually distinguish model defects, tool/fixture defects,
transport failures, and budget limits before drawing architectural conclusions.

The GUI driver checks direct event-handler calls and injected mutex failure using
host stubs and sanitizers. It does not simulate GUI dispatch, RTOS concurrency,
ARM ABI behavior, or physical-device execution. Its positive and negative controls
must pass before cloud evaluation.

The gateway refuses requests when a stop/failure receipt exists or the worker
lease has expired. Transient GET failures receive bounded retries. Ambiguous
request-object creation is reconciled by reading the same UUID object, never
resubmitting inference under another ID. HTTP errors retain their status and
bounded diagnostic text. `--recovery-reason` on the test runner routes an observed
previous stall through Astra before starting a clearly labeled fresh recovery run.
