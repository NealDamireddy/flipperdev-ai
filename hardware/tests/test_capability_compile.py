from copy import deepcopy
from pathlib import Path
import pytest
from flipper_hardware.capability_contract import load_contract
from flipper_hardware.capability_compile import compile_contract, scaffold_spec
from flipper_hardware.errors import HarnessError

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def contract(name="counter"):
    return load_contract(CONTRACTS / (name + ".contract.json"))


def test_counter_template_required_coverage_and_determinism():
    c = contract()
    a = compile_contract(c, Path("/host/one"))
    b = compile_contract(c, Path("/host/two"))
    assert a == b
    assert [x["id"] for x in a["capabilities"]["checks"]] == [
        "interactive.ready",
        "interactive.transition",
        "interactive.exit",
        "interactive.relaunch",
    ]
    assert a["case"]["version"] == 3
    assert c == contract()


def test_settings_template_has_commit_then_real_restart_and_discard():
    s = compile_contract(contract("synthetic-settings"))
    checks = {x["id"]: x for x in s["capabilities"]["checks"]}
    assert set(checks) == {
        "interactive.ready",
        "interactive.transition",
        "interactive.exit",
        "interactive.relaunch",
        "settings.commit_reopen",
        "settings.restart",
        "settings.discard",
    }
    steps = {x["id"]: x for x in s["case"]["steps"]}
    assert any(
        steps[x]["action"] == "launch" for x in checks["settings.restart"]["steps"]
    )
    assert len(checks["settings.discard"]["steps"]) == 9


def test_only_missing_navigation_may_be_filled():
    c = contract()
    actions = c["routes"][0]["actions"]
    c["routes"][0]["actions"] = None
    assert scaffold_spec(c)["case"]["steps"][0]["action"] == "launch"
    with pytest.raises(HarnessError, match="unbound"):
        compile_contract(c)
    filled = compile_contract(c, routes=[{"id": "increment", "actions": actions}])
    assert filled == compile_contract(contract())
    with pytest.raises(ValueError):
        compile_contract(contract(), routes=[{"id": "increment", "actions": actions}])


def test_reject_injected_oracles_or_fixture_actions():
    c = contract()
    c["routes"][0]["actions"] = None
    with pytest.raises(ValueError):
        compile_contract(
            c, routes=[{"id": "increment", "actions": [{"action": "write_fixture"}]}]
        )
    with pytest.raises(ValueError):
        compile_contract(
            c,
            routes=[
                {
                    "id": "increment",
                    "actions": [{"key": "ok", "kind": "short"}],
                    "pixels": [],
                }
            ],
        )


def test_compiled_binding_rejects_tampering():
    from flipper_hardware.capabilities import validate_contract

    s = compile_contract(contract())
    assert validate_contract(s["capabilities"], s["case"], s["cleanup"])
    altered = deepcopy(s["case"])
    altered["steps"][1]["args"]["pixels"][0]["value"] = 0
    with pytest.raises(ValueError):
        validate_contract(s["capabilities"], altered, s["cleanup"])
