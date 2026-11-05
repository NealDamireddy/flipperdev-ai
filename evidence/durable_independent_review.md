# Durable jobs independent review

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

The reviewer ran offline checks in a separate process and inspected the
implementation and receipts. Physical-device operations belong to the lead.

## Crash and safety boundaries

The independent fake persists its device state in a scratch directory. Its
runner subprocess receives SIGKILL after a 512-byte upload prefix, after a
launch that creates a declared settings file, at the Back dispatch boundary,
before the first teardown loader reply, and after an uninstall deletion.
The parent verifies the signal exit status and reopens the durable journal.
Another test holds a live process inside install and sends SIGKILL from its
parent after checking concurrent run and recovery are refused. The live lock
test relies on the kernel lease and makes no assumptions about PID reuse.

Recovery tests inspect the stored install intent, FAP digest, and original
absence receipts. An exact nonempty prefix is eligible for hash-checked
cleanup while idle. A changed or empty prefix, different hardware UID,
incompatible firmware, or foreign loader leaves the target bytes intact.
A deleted absence receipt blocks even the recovery claim. An undeclared file
survives recovery and leaves the job requiring operator action. Faulted
journal writes before install prevent device mutation.

After clean recovery the original attempt remains INTERRUPTED. A subsequent
attempt runs from the beginning with the frozen inputs after the original
specification and FAP are removed or changed. Attempt and recovery
reservations remain spent after process death. A cleanup Back intent stays
spent even when the killed process never reports its result.

## Review findings during implementation

The initial job journal bound a structured timestamp directly as a SQLite
scalar, which prevented job creation. The jobs worker corrected the binding
before the crash tests proceeded. The lead and implementation workers also
received reproductions for a pre-install interruption, an uncheckpointed
verdict at the start of teardown, and a malformed recovery checkpoint whose
missing Back reservations could be interpreted as a fresh budget.

Loader identity on the pinned firmware is a display name. Recovery combines
that observation with the exact installed bytes, original absence receipts,
and a durable launch intent. This attribution assumes exclusive operational
custody of the target paths and loader. The process-kill tests exercise
host-process interruption with the device left connected and powered.

## Offline verification and package

The 25 independent checks passed. The full offline run passed 278 tests, and
`git diff --check` passed. In the fixed implementation, the pre-install
cut reconciles offline, a dedicated event preserves PASS and FAIL before
the first teardown query, and corrupt Back history cannot grant additional
input budget. A fresh attempt also refuses writes on a replacement device
after successful recovery on the original UID.

The inspected 0.5.0 wheel SHA-256 was
`7160e2ef631d6c28afd312dfd08883f01e2fb4cd404b9522858e78eb3b611be6`.
All 13 packaged modules matched the workspace source bytes. The installed
`flipper-hw` console script exposed the five job commands from a scratch
directory outside the repository with an empty environment. The wheel
lists pyserial and Pillow as base requirements, with pytest and uFBT in
optional extras.

The live fault scripts invoke real production operations. The upload
barrier returns from the first serial frame write and precedes any later
frame. The case barrier intercepts entry to a dedicated wait after the
saved-config step. The uninstall barrier occurs after the real device
operation reports verified absence and before the outer journal acknowledges
it. The parent validates the marker PID against its own child, sends
SIGKILL, and records the child's wait status. All three scratch specs
preserve the assertions from their shipped counterparts. Only the launch
targets and local app paths change, plus one 17-second wait in the
Pomodoro case.

## Live receipt verification

All three successful barriers have matching marker and child PIDs, ordered
timestamps, verified hashes for the captured wire files, and wait status
`-9`. The recorded worker digest matches the reviewed fault script. All
three job databases passed SQLite integrity checking. The completed
recovery and fresh-attempt reports indexed 343 artifacts in total. Their
recorded byte counts and SHA-256 digests all matched the files. The nine
claimed attempt and recovery receipts match the UID and firmware profile in
the independent final observation. The installed modules used for these
runs also match all 13 wheel modules byte for byte.

- **Partial upload.** The captured TX ends in one valid RPC storage-write
  continuation frame carrying the first 512 bytes of the frozen 3,096-byte
  Counter FAP. The recovery uninstall readback matches those 512 bytes
  exactly. SQLite shows `install_started` followed by `attempt_interrupted`
  without an install completion. Recovery proves target absence. Attempt 2
  starts from the frozen specification and passes all six assertions.
  [Kill receipt](durable_live/partial_upload_fault/kill.json) ·
  [Recovery report](durable_live/partial_upload/recoveries/0001/report.json) ·
  [Fresh attempt](durable_live/partial_upload/attempts/0002/report.json)
- **Case wait.** Pomodoro's durable step is STARTED at the dedicated wait.
  The saved-config readback before the cut and the declared file readback
  before recovery deletion both contain `1a051e01`. Recovery spends two
  Back gestures, observes an idle loader, and verifies the declared root
  and FAP absent. Its FAP readback equals the pinned Pomodoro artifact
  byte for byte. Attempt 2 passes all 14 assertions.
  [Kill receipt](durable_live/case_wait_fault/kill.json) ·
  [Recovery report](durable_live/case_wait/recoveries/0001/report.json) ·
  [Fresh attempt](durable_live/case_wait/attempts/0002/report.json)
- **Teardown.** An early overlapping invocation spent attempt 1 and
  returned `device_busy` with an unclaimed connection, an empty setup,
  exit code 2, and no fault barrier. Journal-only recovery consumed the
  first recovery reservation. Attempt 2 reached the real uninstall
  barrier. The uninstall readback matches the full frozen FAP, and the
  device operation had verified absence when SIGKILL interrupted the
  process. SQLite ends the interrupted attempt at `cleanup_uninstall_started`
  and retains the earlier PASS. Recovery 2 observes absence and issues no
  second uninstall. Attempt 3 passes all six assertions.
  [Contention receipt](durable_live/cleanup_uninstall_fault/kill.json) ·
  [Kill receipt](durable_live/cleanup_uninstall_fault2/kill.json) ·
  [Recovery report](durable_live/cleanup_uninstall/recoveries/0002/report.json) ·
  [Fresh attempt](durable_live/cleanup_uninstall/attempts/0003/report.json)

For both Counter builds, the archived source manifest matches the checked-in
Counter source bytes. The compiled FAP matches its recorded digest and
the frozen job input. The Pomodoro frozen FAP matches the digest and
bytes of the repository's pinned artifact.

The final read-only receipt uses the wheel's installed module outside the
checkout with neither Codex nor API-key environment variables present.
The raw CLI record confirms an idle loader. I matched all four final
`STORAGE_NOT_EXIST` results to their command IDs in the raw RX stream
for the three FAP paths and the Pomodoro fixture root.
[Final observation](durable_live/final_check/final.json)

The offline and physical receipts support the three requested process-kill
boundaries. The physical USB connection remained attached and powered
through those tests. Power loss and physical unplug were outside this
verification.
