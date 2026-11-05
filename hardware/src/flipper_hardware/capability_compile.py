"""Deterministic, fixed required-check templates; navigation is the only fillable slot."""

from copy import deepcopy
import hashlib
import json
from .capability_contract import (
    POLICY_VERSION,
    members,
    require,
    required_ids,
    validate_contract,
)
from .errors import HarnessError


def contract_hash(contract):
    return hashlib.sha256(
        json.dumps(
            contract, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
    ).hexdigest()


def scaffold_spec(contract, base=None):
    """Offline staging spec only. Never represents a completed capability plan."""
    c = validate_contract(contract)
    return {
        "version": 1,
        "name": c["name"],
        "app": deepcopy(c["app"]),
        "fixture_roots": deepcopy(c["fixture_roots"]),
        "cleanup": deepcopy(c["cleanup"]),
        "case": {
            "version": 3,
            "name": c["name"],
            "steps": [
                {
                    "id": "staging_launch",
                    "action": "launch",
                    "args": {"remote": c["app"]["remote"]},
                }
            ],
            "assertions": [],
        },
    }


def compile_contract(contract, base=None, routes=None):
    c = validate_contract(contract)
    if routes is not None:
        require(isinstance(routes, list), "route fills must be an array")
        seen = set()
        index = {r["id"]: r for r in c["routes"]}
        for fill in routes:
            members(fill, "id actions")
            rid = fill["id"]
            require(
                rid in index and rid not in seen and index[rid]["actions"] is None,
                "only missing routes can be filled once",
            )
            seen.add(rid)
            index[rid]["actions"] = deepcopy(fill["actions"])
        c = validate_contract(c)
    missing = [r["id"] for r in c["routes"] if r["actions"] is None]
    if missing:
        raise HarnessError(
            "blocked_navigation",
            "Navigation routes are unbound",
            details={"routes": missing},
        )
    spec = scaffold_spec(c, base)
    steps = []
    assertions = []
    checks = []
    routeindex = {r["id"]: r for r in c["routes"]}

    def step(action, args):
        sid = f"s{len(steps):03d}"
        steps.append({"id": sid, "action": action, "args": args})
        return sid

    def observe(state, role="expectation"):
        sid = step(
            "observe_state",
            {
                "state_id": state,
                "pixels": deepcopy(c["states"][state]["pixels"]),
                "timeout_seconds": 2.0,
                "poll_interval_seconds": 0.5,
                "max_samples": 4,
                "role": role,
            },
        )
        assertions.append({"step": sid, "check": "state_matches", "expected": True})
        return sid

    def launch():
        return step("launch", {"remote": c["app"]["remote"]})

    def route(rid):
        r = routeindex[rid]
        observe(r["from"], "precondition")
        for a in r["actions"]:
            if "key" in a:
                step("press", deepcopy(a))
            else:
                step("wait", {"seconds": a["wait_seconds"]})
        if r["to"] == "idle":
            sid = step("command", {"name": "loader_info"})
            assertions.append(
                {
                    "step": sid,
                    "check": "output_equals",
                    "expected": "No application is running",
                }
            )
        else:
            observe(r["to"])

    def check(cid, fn):
        start = len(steps)
        fn()
        checks.append({"id": cid, "steps": [s["id"] for s in steps[start:]]})

    i = c["interactive"]
    check("interactive.ready", lambda: (launch(), observe(i["ready"])))
    check("interactive.transition", lambda: route(i["transition"]))
    check("interactive.exit", lambda: route(i["exit"]))
    check("interactive.relaunch", lambda: (launch(), observe(i["relaunch"])))
    s = c["settings"]
    if s is not None:
        check(
            "settings.commit_reopen",
            lambda: (
                route(s["enter"]),
                route(s["edit"]),
                route(s["commit"]),
                route(s["leave"]),
                route(s["reopen"]),
            ),
        )
        check(
            "settings.restart",
            lambda: (
                route(s["exit"]),
                launch(),
                observe(i["relaunch"]),
                route(s["restore"]),
            ),
        )
        if s["discard"] is not None:
            check(
                "settings.discard",
                lambda: (
                    route(s["discard"]["edit"]),
                    route(s["discard"]["leave"]),
                    route(s["discard"]["reopen"]),
                ),
            )
        if s["applied_required"]:
            check("settings.applied", lambda: route(s["applied"]))
    require(len(steps) <= 120, "compiled plan exceeds 120 steps")
    require(
        sum(s["action"] == "press" for s in steps) <= 32,
        "compiled scenario exceeds 32 presses",
    )
    require(
        sum(s["args"].get("max_samples", 0) for s in steps) <= 120,
        "compiled plan exceeds 120 observation samples",
    )
    require(
        sum(
            s["args"].get("timeout_seconds", 0) + s["args"].get("seconds", 0)
            for s in steps
        )
        <= 120,
        "compiled plan exceeds 120 seconds wait budget",
    )
    require(
        [x["id"] for x in checks] == required_ids(c),
        "internal required coverage mismatch",
    )
    spec["case"].update(steps=steps, assertions=assertions)
    spec["capabilities"] = {
        "version": 2,
        "policy_version": POLICY_VERSION,
        "contract_hash": contract_hash(c),
        "contract": c,
        "checks": checks,
    }
    return spec
