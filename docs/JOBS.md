# Durable verification jobs

Run shell commands from `hardware/` with its independently installed environment; see [hardware setup](HARDWARE.md#setup).

A job freezes one [verification specification](VERIFICATION.md) and its FAP, then
keeps a local journal of every attempt and recovery. Use the same job directory
from a new terminal after an interruption. The CLI needs Python 3.11 or later on
a supported POSIX host. Hardware operations also need USB access and the pinned
firmware profile. The job runs without Codex, a model service, or credentials.

## Create and run a job

Run these commands from `hardware/` with `flipper-hw` on your PATH, or use
`.venv/bin/flipper-hw`. Choose a new job directory under an existing parent.

```sh
JOB=.local/counter-job

flipper-hw job-create cases/counter.verify.json --job-dir "$JOB" \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
  --max-attempts 3 --max-recoveries 5

flipper-hw job-status "$JOB"
flipper-hw discover
flipper-hw job-run "$JOB"
```

`job-create` validates the entire specification without opening USB. A source
specification requires an explicitly provisioned uFBT executable, SDK, and
toolchain. It builds once during creation. An artifact specification uses the
supplied FAP after checking its SHA-256 and requires no build flags. Creation
writes a normalized `spec.json` referring to the frozen `app.fap` in the job
directory and records both hashes in the journal. It publishes `READY` after
syncing the frozen inputs. Later attempts use the frozen bytes, so edits to or
removal of the original project, specification, or artifact have no effect.
If creation stops before `READY`, use a new directory to create the job again.

Close qFlipper, disconnect Flipper Lab, and leave the device at its home screen
before running the job. Add `--port /dev/...` to `job-run`, `job-recover`, or
`job-resume` when selecting a serial port. These commands also accept
`--timeout` for device I/O in seconds (default 5, allowed range 0.1–60).
The first eligible device probe binds the job to that device's `hardware.uid`.
Subsequent attempts and device-side recovery require that same UID and the
pinned firmware profile. The job lock excludes overlapping mutations of one
job, and the serial lease excludes concurrent harness sessions on the port.

## After an interruption

```sh
flipper-hw job-status "$JOB"
flipper-hw job-recover "$JOB"
flipper-hw job-status "$JOB"
flipper-hw job-run "$JOB"
```

Use `job-recover` to reconcile the prior attempt without starting a case.
When the journal shows no committed install intent, recovery can finish without
USB. Otherwise it probes the bound device and checks the ownership evidence
before acting. It uses the original absence proofs, the frozen FAP hash, and
the recorded launch intent to decide which actions are permitted. For an
interrupted install, it can remove a nonempty, byte-for-byte prefix of the
frozen FAP when the loader is idle and the journal records neither completed
installation nor launch activity. It limits fixture cleanup to declared paths
under roots that were absent before installation. Unknown contents remain on
the device and can prevent a clean result. Each committed Back intent consumes
the original cleanup budget even if a process exits before recording delivery.

Use `job-resume "$JOB"` to combine recovery and a fresh attempt in one command.
Once recovery succeeds and the job is eligible, the entire case runs from its
first step in a new evidence directory. The interrupted attempt and its verdict
remain in the journal. A failed assertion remains terminal after clean recovery.
Review the recovery error if the job reaches `NEEDS_OPERATOR`. A later recovery
command can check again after the reported condition is resolved, within the
remaining budget.

The default budgets are three attempts and five recoveries per job. Creation
sets both limits. Each attempt or recovery reserves its slot before work begins,
so an interrupted operation still counts. A normal `job-run` from `READY` or
`RECOVERED` consumes one attempt. A clean terminal result is idempotent and can
be queried again without a device operation.

## Status, verdicts, and evidence

Every command prints JSON. Read `job_state` for lifecycle state and
`test_verdict` for the latest attempt's assertion outcome. Recovery has a
separate verdict in its receipt. For example, `RECOVERED` with `NOT_RUN`
records clean reconciliation before an assertion verdict was reached.

| Job state | Meaning |
| --- | --- |
| `READY` | Frozen inputs are available for the first attempt. |
| `RUNNING`, `RECOVERING` | An attempt or recovery is in progress. |
| `INTERRUPTED` | The prior operation exited before completing. Recover before running again. |
| `ERROR` | An attempt ended with an execution or cleanup error. Recover before running again. |
| `NEEDS_OPERATOR` | Recovery could not establish safe, complete cleanup. The recovery receipt records the reason. |
| `RECOVERED` | Reconciliation completed and a fresh attempt is eligible if budget remains. |
| `PASS` | A completed attempt passed its assertions and cleanup. |
| `FAIL` | An assertion failed and cleanup or subsequent recovery completed. |
| `OBSERVATION` | An assertion-free attempt completed with clean teardown. |

Exit code **0** means an `OK` or `PASS` response, **1** a terminal `FAIL`,
**2** an error, interruption, or blocked operation, and **3** a terminal
`OBSERVATION`. A `job-status` response can exit 0 while a job is still running.
Inspect the state and verdict when automation needs to distinguish that from
a test result.

The authoritative state lives in `job.sqlite3`. SQLite uses WAL and full
synchronous commits for the append-only event history and operation
reservations. The journal records checkpoints around device mutations.
`job-status` reads a snapshot and shows a stale `RUNNING` or `RECOVERING` row
as `INTERRUPTED` when the owning process no longer holds the lock. The next
mutating command persists that transition. `jobsummary.json` and `summary.md`
are convenience views that can lag after a kill. Individual receipts and
captured artifacts live in `attempts/0001/`, `recoveries/0001/`, and subsequent
numbered directories. Keep the job directory together, including any SQLite
sidecar files.

## Operating limits

Keep the job directory on a trusted local filesystem. The checks assume
exclusive custody of the test app and declared fixture paths from the first
absence check through recovery. Keep other clients and writers away from those
paths during downtime. A matching file or app name alone cannot establish who
wrote it. In particular, ownership checks cannot distinguish a same-name,
byte-identical replacement by an external writer.

The live partial-upload drill used SIGKILL while a real device held an
incomplete upload. A new process reported the interruption, recovered the
device, and a fresh attempt passed. This evidence covers process termination
with the host and device powered. SQLite and file syncs support local recovery.
Power loss, filesystem damage, and changes to the device during downtime have
separate failure modes. The raw kill, recovery and rerun receipts under
`evidence/durable_live/` were removed during cleanup. The retained
[durable acceptance report](../evidence/DURABLE_ACCEPTANCE.md) summarizes the
historical drill; the omitted raw receipts cannot be independently replayed from Git.
