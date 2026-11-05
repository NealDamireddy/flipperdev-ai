# Required acceptance validation — 2026-11-05

Hardware package 0.7.0 adds fixed required checks, v2 app behavior contracts,
and acceptance verdicts propagated through durable jobs and the controller.

- Full offline suite: **393 passed** in 13.99 seconds.
- All five example verification specifications validate. Lockfile check and
  `git diff --check` pass.
- Wheel and source distribution built offline; wheel installed into a fresh
  Python 3.12 environment with only runtime dependencies.
- Real USB device responded and its loader was idle. The installed wheel's
  durable job rejected Official **1.5.1-rc**, commit **3c1fa458**, because
  writes require the existing pinned Official **1.5.1** profile.
- Actual result: acceptance **ERROR**, device readiness **ERROR**, artifact
  compatibility **PASS**, all six remaining required checks **NOT_RUN**.
  No application was installed or launched; no device cleanup was needed.
  Serial connection was released. Raw transmit evidence contains only handshake
  and diagnostic commands.

`job-result.json` retains the durable view; `report.json`, CLI/serial captures
and the input snapshot retain the underlying attempt. Absolute paths in original
receipts point to the temporary run location; corresponding capture basenames
are archived here unchanged. `package.json` records the wheel hash.

Positive and deliberate-negative full acceptance are covered with simulated
devices in offline tests. **Successful v2 acceptance on physical hardware was
not established in this run.** It requires the supported firmware profile,
then the positive and negative required Counter cases can be run.

No model calls or firmware modifications were performed. See
[the independent review](../required_checks_review.md) for adversarial checks
and the limits of these guarantees.
