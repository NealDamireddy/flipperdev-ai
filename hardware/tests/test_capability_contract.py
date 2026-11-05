from copy import deepcopy
from pathlib import Path
import json
import pytest
from flipper_hardware.capability_contract import load_contract, validate_contract
from flipper_hardware.errors import HarnessError

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def counter():
    return load_contract(CONTRACTS / "counter.contract.json")


def settings():
    return load_contract(CONTRACTS / "synthetic-settings.contract.json")


def test_profiles_accept_resolved_examples():
    assert counter()["profile"] == "interactive/v1"
    assert settings()["settings"]["b"] == 2


@pytest.mark.parametrize(
    "change",
    [
        "unknown",
        "duplicate",
        "weak_pixels",
        "weak_transition",
        "candidate",
        "unresolved",
    ],
)
def test_reject_contract_weakening(change):
    c = counter()
    if change == "unknown":
        c["extra"] = True
    if change == "duplicate":
        c["requirements"][1] = deepcopy(c["requirements"][0])
    if change == "weak_pixels":
        c["states"]["one"]["pixels"] = c["states"]["zero"]["pixels"]
    if change == "weak_transition":
        c["routes"][0]["actions"] = [{"wait_seconds": 0}]
    if change == "candidate":
        c["requirements"][0]["source"] = "source_candidate"
    if change == "unresolved":
        c["requirements"][0]["status"] = "needs_input"
    with pytest.raises((ValueError, HarnessError)):
        validate_contract(c)


def test_source_candidate_is_blocked_expectation():
    c = counter()
    c["requirements"][0]["source"] = "source_candidate"
    with pytest.raises(HarnessError) as e:
        validate_contract(c)
    assert e.value.code == "blocked_expectation"


@pytest.mark.parametrize(
    "change",
    [
        "same_value",
        "same_oracle",
        "bad_type",
        "discard_unknown",
        "applied_missing",
        "outside_weak",
    ],
)
def test_reject_settings_weakness(change):
    c = settings()
    s = c["settings"]
    if change == "same_value":
        s["b"] = s["a"]
    if change == "same_oracle":
        c["states"]["b"]["pixels"] = c["states"]["a"]["pixels"]
    if change == "bad_type":
        s["a"] = True
    if change == "discard_unknown":
        s["discard_supported"] = None
    if change == "applied_missing":
        s["applied_required"] = True
    if change == "outside_weak":
        c["states"]["outside"]["pixels"] = c["states"]["b"]["pixels"]
    with pytest.raises(ValueError):
        validate_contract(c)


def test_json_duplicate_keys_rejected(tmp_path):
    p = tmp_path / "x.json"
    p.write_text('{"version":1,"version":1}')
    with pytest.raises(ValueError, match="duplicate"):
        load_contract(p)


def test_applied_effect_cannot_be_idle_or_same_settings_oracle():
    for route_id in ("settings_exit", "commit"):
        c = settings()
        c["settings"]["applied_required"] = True
        c["settings"]["applied"] = route_id
        c["requirements"].append(
            {
                "id": "settings.applied",
                "statement": "Effect is observed",
                "status": "resolved",
                "source": "user",
                "evidence": "Accepted effect oracle",
            }
        )
        with pytest.raises(ValueError, match="applied effect"):
            validate_contract(c)


def test_nonfinite_json_rejected(tmp_path):
    p = tmp_path / "nan.json"
    p.write_text('{"version":NaN}')
    with pytest.raises(ValueError, match="Nonfinite"):
        load_contract(p)
