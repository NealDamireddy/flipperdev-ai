"""Portable, closed-schema intent contracts. No device or model dependencies."""

from copy import deepcopy
import json
import re
from pathlib import Path
from .errors import HarnessError

POLICY_VERSION = "capability-framework/v1"
PROFILES = ("interactive/v1", "interactive.saved_settings.explicit_save/v1")


def require(ok, message):
    if not ok:
        raise ValueError("capability contract: " + message)


def members(value, keys):
    require(
        isinstance(value, dict) and set(value) == set(keys.split()),
        "unexpected or missing members: " + keys,
    )


def identifier(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value),
        "invalid identifier",
    )


def distinct(states, a, b):
    pa = {(p["x"], p["y"]): p["value"] for p in states[a]["pixels"]}
    return any(
        (p["x"], p["y"]) in pa and pa[p["x"], p["y"]] != p["value"]
        for p in states[b]["pixels"]
    )


def validate_actions(actions):
    require(
        isinstance(actions, list) and 1 <= len(actions) <= 24,
        "route needs bounded actions",
    )
    presses = 0
    for action in actions:
        require(isinstance(action, dict), "invalid route action")
        if "key" in action:
            members(action, "key kind")
            require(
                action["key"] in ("up", "down", "left", "right", "ok", "back")
                and action["kind"] == "short",
                "invalid input",
            )
            presses += 1
        else:
            members(action, "wait_seconds")
            require(
                type(action["wait_seconds"]) in (int, float)
                and 0 <= action["wait_seconds"] <= 10,
                "invalid wait",
            )
    require(1 <= presses <= 12, "route exceeds 12 presses")


def required_ids(c):
    ids = [
        "interactive.ready",
        "interactive.transition",
        "interactive.exit",
        "interactive.relaunch",
    ]
    s = c["settings"]
    if s is not None:
        ids += ["settings.commit_reopen", "settings.restart"]
        if s["discard"] is not None:
            ids.append("settings.discard")
        if s["applied_required"]:
            ids.append("settings.applied")
    return ids


def validate_contract(raw):
    c = deepcopy(raw)
    members(
        c,
        "version name profile app fixture_roots cleanup requirements states routes interactive settings",
    )
    require(type(c["version"]) is int and c["version"] == 1, "unsupported version")
    require(c["profile"] in PROFILES, "unsupported profile")
    require(isinstance(c["name"], str) and 0 < len(c["name"]) <= 160, "invalid name")
    require(isinstance(c["app"], dict), "app must be object")
    require(
        set(c["app"]) in ({"project", "remote"}, {"artifact", "sha256", "remote"}),
        "invalid app members",
    )
    require(
        all(isinstance(v, str) and v for v in c["app"].values()), "invalid app values"
    )
    require(isinstance(c["fixture_roots"], list), "invalid roots")
    members(c["cleanup"], "files directories back_presses")
    states = c["states"]
    require(isinstance(states, dict) and 2 <= len(states) <= 32, "expected 2–32 states")
    for name, state in states.items():
        identifier(name)
        require(name != "idle", "reserved state name")
        members(state, "description pixels")
        require(
            isinstance(state["description"], str) and bool(state["description"]),
            "state description required",
        )
        require(
            isinstance(state["pixels"], list) and 1 <= len(state["pixels"]) <= 256,
            "invalid pixel predicate",
        )
        seen = set()
        for p in state["pixels"]:
            members(p, "x y value")
            require(
                type(p["x"]) is int
                and 0 <= p["x"] < 128
                and type(p["y"]) is int
                and 0 <= p["y"] < 64
                and type(p["value"]) is int
                and p["value"] in (0, 255),
                "invalid pixel",
            )
            pos = (p["x"], p["y"])
            require(pos not in seen, "duplicate pixel")
            seen.add(pos)
    require(
        isinstance(c["routes"], list) and 2 <= len(c["routes"]) <= 32, "invalid routes"
    )
    routes = {}
    for r in c["routes"]:
        members(r, "id from to actions")
        identifier(r["id"])
        require(r["id"] not in routes, "duplicate route")
        require(
            r["from"] in states and (r["to"] in states or r["to"] == "idle"),
            "unknown route state",
        )
        if r["actions"] is not None:
            validate_actions(r["actions"])
        routes[r["id"]] = r

    def route(ref, start=None, end=None):
        require(isinstance(ref, str) and ref in routes, "unknown route reference")
        r = routes[ref]
        require(start is None or r["from"] == start, "route start mismatch")
        require(end is None or r["to"] == end, "route destination mismatch")
        return r

    i = c["interactive"]
    members(i, "ready transition exit relaunch transition_oracle")
    require(
        i["transition_oracle"] == "static_pixels",
        "v1 transition requires declared static pixel anchors",
    )
    require(
        i["ready"] in states and i["relaunch"] in states, "unknown interactive state"
    )
    t = route(i["transition"], i["ready"])
    require(
        t["to"] in states and distinct(states, t["from"], t["to"]),
        "transition needs distinguishable oracles",
    )
    if t["actions"] is not None:
        require(
            sum("key" in a for a in t["actions"]) == 1,
            "transition requires exactly one designated input",
        )
    route(i["exit"], t["to"], "idle")
    s = c["settings"]
    require(
        (s is not None) == (c["profile"] == PROFILES[1]), "settings profile mismatch"
    )
    if s is not None:
        members(
            s,
            "id type units domain a b c states enter edit commit leave reopen exit restore discard_supported discard applied_required applied",
        )
        identifier(s["id"])
        require(
            s["type"] in ("integer", "boolean", "enum") and isinstance(s["units"], str),
            "invalid setting type/units",
        )
        require(
            isinstance(s["domain"], list)
            and 2 <= len(s["domain"]) <= 256
            and all(type(v) in (int, str, bool) for v in s["domain"]),
            "invalid legal domain",
        )
        require(len({type(v) for v in s["domain"]}) == 1, "domain must be homogeneous")
        require(
            s["type"] != "integer" or all(type(v) is int for v in s["domain"]),
            "integer domain required",
        )
        require(
            s["type"] != "boolean" or all(type(v) is bool for v in s["domain"]),
            "boolean domain required",
        )
        require(
            len({json.dumps(v) for v in s["domain"]}) == len(s["domain"]),
            "duplicate domain values",
        )
        require(
            type(s["a"]) is type(s["domain"][0])
            and type(s["b"]) is type(s["domain"][0]),
            "A/B value types must match domain",
        )
        require(
            s["a"] in s["domain"] and s["b"] in s["domain"] and s["a"] != s["b"],
            "A/B must be different legal values",
        )
        members(s["states"], "a b c")
        a, b = s["states"]["a"], s["states"]["b"]
        require(
            a in states and b in states and distinct(states, a, b),
            "A/B need distinguishable predicates",
        )
        route(s["enter"], i["relaunch"], a)
        route(s["edit"], a, b)
        committed = route(s["commit"], b)["to"]
        require(committed in states, "commit must observe state")
        outside = route(s["leave"], committed)["to"]
        require(
            outside in states and distinct(states, b, outside),
            "leave needs distinguishable outside-settings state",
        )
        route(s["reopen"], outside, b)
        route(s["exit"], b, "idle")
        route(s["restore"], i["relaunch"], b)
        require(
            type(s["discard_supported"]) is bool
            and s["discard_supported"] == (s["discard"] is not None),
            "discard semantics must be explicitly resolved",
        )
        if s["discard"] is not None:
            members(s["discard"], "edit leave reopen")
            cc = s["states"]["c"]
            require(type(s["c"]) is type(s["domain"][0]), "C type must match domain")
            require(
                s["c"] in s["domain"]
                and s["c"] != s["b"]
                and cc in states
                and distinct(states, b, cc),
                "C must differ from B with a distinguishable predicate",
            )
            route(s["discard"]["edit"], b, cc)
            discarded = route(s["discard"]["leave"], cc)["to"]
            require(
                discarded in states and distinct(states, cc, discarded),
                "discard must leave to distinguishable outside state",
            )
            route(s["discard"]["reopen"], discarded, b)
        else:
            require(
                s["c"] is None and s["states"]["c"] is None,
                "C requires discard semantics",
            )
        require(
            type(s["applied_required"]) is bool, "applied_required must be explicit"
        )
        require(
            s["applied_required"] == (s["applied"] is not None),
            "required applied behavior needs an oracle route",
        )
        if s["applied_required"]:
            effect = route(s["applied"], b)["to"]
            require(
                effect in states and distinct(states, b, effect),
                "applied effect requires a distinguishable observable state",
            )
    ids = required_ids(c)
    require(isinstance(c["requirements"], list), "requirements must be list")
    require(
        len(c["requirements"]) == len(ids)
        and {r.get("id") for r in c["requirements"] if isinstance(r, dict)} == set(ids),
        "exact required profile requirements missing",
    )
    blocked = []
    for r in c["requirements"]:
        members(r, "id statement status source evidence")
        require(
            isinstance(r["statement"], str) and bool(r["statement"]),
            "requirement statement required",
        )
        require(
            r["status"] in ("resolved", "needs_input")
            and r["source"] in ("user", "documented", "source_candidate"),
            "invalid provenance",
        )
        require(
            isinstance(r["evidence"], str) and 0 < len(r["evidence"]) <= 4096,
            "requirement needs provenance evidence",
        )
        if r["status"] != "resolved" or r["source"] == "source_candidate":
            blocked.append(r["id"])
    if blocked:
        raise HarnessError(
            "blocked_expectation",
            "Expected behavior needs clarification",
            details={"requirements": blocked},
        )
    return c


def load_contract(path):
    with Path(path).open("rb") as stream:
        data = stream.read(1024 * 1024 + 1)
    require(len(data) <= 1024 * 1024, "contract exceeds 1MiB")

    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    def reject_constant(value):
        raise ValueError("Nonfinite JSON value: " + value)

    return validate_contract(
        json.loads(data, object_pairs_hook=pairs, parse_constant=reject_constant)
    )
