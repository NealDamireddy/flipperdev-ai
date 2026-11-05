# Portable capability contracts

These JSON contracts describe expected behavior before execution. `counter.contract.json` describes the repository counter fixture. `synthetic-settings.contract.json` demonstrates the saved-settings profile using synthetic screen predicates: it is for offline compiler tests and is **not a deployable settings-app test**.

Hardware execution remains blocked by the admitted-firmware mismatch. Neither compilation nor successful offline tests prove hardware behavior.

## Fixed policy and fillable navigation

`interactive/v1` requires ready, one meaningful input transition, controlled exit to an idle loader, and relaunch. `interactive.saved_settings.explicit_save/v1` adds a selected, named setting with a finite homogeneous domain, different legal A/B values, edit/commit/leave/reopen, and a real exit/relaunch/restore. Declared discard support adds C != B, discard/leave/reopen. An applied-effect objective requires its own route and oracle. This profile does not cover autosave or save-on-exit.

States have semantic descriptions and fixed pixel predicates. The transition declares static anchors, and before/after predicates must conflict at a shared pixel. This is a declared observation precondition, not automated proof that an arbitrary pixel is causally meaningful. Each required behavior needs a statement and documented or user-resolved provenance. Source-derived candidates and `needs_input` stop compilation with `blocked_expectation`.

Each route has immutable `from` and `to` state guards. Only `actions: null` may be filled by a navigation agent. Fills are arrays of `{id, actions}`; actions are short key presses (`{key, kind:"short"}`) or bounded waits (`{wait_seconds}`). Every route must contain at least one press; the meaningful transition exactly one. The agent cannot change states, requirements, domains, or check coverage. Unknown guards stop navigation rather than authorize exploratory button presses.

The compiler emits version-3 runner steps and version-2 capability bindings containing the canonical contract and its hash. Validation recompiles the contract and compares the complete case, bindings, app, roots, and cleanup. Metadata therefore cannot be weakened separately from the fixed templates. This is structural validation, not a signature or independent provenance verification: callers must freeze and authenticate the accepted contract using the durable controller.

Limits are 12 presses per route, 32 presses per compiled scenario, 120 steps, 120 observation samples and 120 seconds of declared waits and observation deadlines. Each generated observation uses a two-second deadline, 500ms polling and four samples. Limits are policy bounds, not hardware timing guarantees.

`scaffold_spec` is exclusively for offline artifact staging. It deliberately lacks capability bindings and must never be dispatched as the accepted capability plan. Execute only `compile_contract` output after firmware admission and artifact/contract freezing. Relative project/artifact references are interpreted against the contract directory by the surrounding verification/controller layer; compilation itself is filesystem-independent.

Storage-file assertions remain available through the existing generic verification runner. This first capability schema does not expose storage corroboration as an agent-fillable parameter; file bytes are never used as a substitute for required settings UI restoration. Cleanup is delegated to the existing scoped verification cleanup policy.
