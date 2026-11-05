from copy import deepcopy

import pytest

from flipper_hardware.recovery import recover_attempt
from test_observer import DurableDevice
from test_verification import FAP, FILE, REMOTE, ROOT, run, sha, spec


def interrupted(tmp_path, spec, device, stop):
    latest = {}

    def observe(event, report):
        if event == stop:
            latest.update(deepcopy(report))
            raise OSError("interrupted after checkpoint")

    assert run(tmp_path, spec, device.factory, observer=observe)["error"]["code"] == "journal_failed"
    assert latest
    return latest


def recover(tmp_path, checkpoint, device, suffix="", **kwargs):
    return recover_attempt(tmp_path / "spec.json", checkpoint, tmp_path / f"recovery{suffix}",
                           device_factory=device.factory, **kwargs)


@pytest.mark.parametrize("content,expected", [
    (None, "CLEAN"), ("partial", "CLEAN"), ("full", "CLEAN"),
    ("mismatch", "NEEDS_OPERATOR"), ("empty", "NEEDS_OPERATOR"),
])
def test_interrupted_install_readback(tmp_path, spec, content, expected):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "install_started")
    artifact = FAP.read_bytes()
    candidates = {"partial": artifact[:512], "full": artifact, "mismatch": b"foreign", "empty": b""}
    if content is not None:
        device.remote[REMOTE] = candidates[content]
    report = recover(tmp_path, checkpoint, device)
    assert report["recovery_verdict"] == expected
    if content == "partial":
        assert report["remote"]["match"] == "prefix"
        assert report["remote"]["observed_bytes"] == 512
        assert report["remote"]["observed_sha256"] == sha(artifact[:512])
    if expected == "CLEAN":
        assert report["status"] == "OK" and report["test_verdict"] == "NOT_RUN"
        assert REMOTE not in device.remote
    else:
        assert report["status"] == "ERROR"
        assert device.remote[REMOTE] == candidates[content]


@pytest.mark.parametrize("foreign", ["uid", "profile", "loader", "missing_app", "changed_app", "ambiguous_launch"])
def test_recovery_rejects_ownership_mismatch(tmp_path, spec, foreign):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "launch_finished")
    if foreign == "uid":
        device.uid = "different device"
    if foreign == "profile":
        probe = device.probe()
        probe["identity"]["firmware.version"] = "other"
        device.probe = lambda: probe
    if foreign == "loader":
        device.app = "unrelated app"
    if foreign == "missing_app":
        del device.remote[REMOTE]
    if foreign == "changed_app":
        device.remote[REMOTE] = b"replacement"
    if foreign == "ambiguous_launch":
        checkpoint["setup"]["launch_intents"][-1]["status"] = "ERROR"
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device)
    assert report["recovery_verdict"] == "NEEDS_OPERATOR"
    assert device.calls[len(before):] == ["claim", "release"]


def test_recovery_rejects_tampered_frozen_artifact_before_lease(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "install_finished")
    path = tmp_path / "counter.fap"
    path.write_bytes(path.read_bytes() + b"modified")
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device)
    assert report["error"]["code"] == "artifact_hash_mismatch"
    assert device.calls == before


def test_interrupted_cleanup_resumes_idempotently(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "cleanup_remove_file_finished")
    assert FILE not in device.remote and REMOTE in device.remote
    report = recover(tmp_path, checkpoint, device)
    assert report["recovery_verdict"] == "CLEAN"
    assert not device.remote
    assert device.calls.count(("remove_file", FILE)) == 1
    assert device.calls.count("back") == 1


def test_running_owned_app_and_unknown_fixture_contents(tmp_path, spec):
    device = DurableDevice(residue=True)
    checkpoint = interrupted(tmp_path, spec, device, "launch_finished")
    report = recover(tmp_path, checkpoint, device)
    assert report["recovery_verdict"] == "NEEDS_OPERATOR"
    assert device.calls.count("back") == 1
    assert REMOTE not in device.remote
    assert device.remote == {ROOT: None, f"{ROOT}/cache": None, f"{ROOT}/cache/unknown": b"never delete"}


def test_started_back_intents_count_across_recoveries(tmp_path, spec, monkeypatch):
    monkeypatch.setattr("flipper_hardware.verification._CaseDevice._settle_after_back",
                        lambda case: ({}, case.device.app))
    device = DurableDevice(stuck=True)
    checkpoint = interrupted(tmp_path, spec, device, "cleanup_back_started")
    assert device.calls.count("back") == 0
    latest = {}

    def observe(event, report):
        if event == "cleanup_back_started":
            latest.update(deepcopy(report))
            raise OSError("journal unavailable")

    first = recover(tmp_path, checkpoint, device, observer=observe)
    assert first["error"]["code"] == "journal_failed"
    assert device.calls.count("back") == 0
    assert latest["recovery_back_actions"][0]["status"] == "STARTED"
    second = recover(tmp_path, latest, device, "2")
    assert second["error"]["code"] == "app_close_failed"
    assert second["recovery_verdict"] == "NEEDS_OPERATOR"
    assert device.calls.count("back") == 0
    assert second["back_budget"] == {"limit": 2, "original_intents": 1, "prior_recovery_intents": 1}


def test_missing_checkpoint_needs_no_device(tmp_path):
    def no_device(*args, **kwargs):
        pytest.fail("no mutation intent reached device")

    report = recover_attempt(tmp_path / "spec.json", {}, tmp_path / "recovery", device_factory=no_device)
    assert report["status"] == "OK"
    assert report["recovery_verdict"] == "CLEAN"
    assert report["reason"] == "no_durable_install_intent"


def test_durably_closed_app_cannot_be_adopted_again(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "cleanup_close_finished")
    assert checkpoint["setup"]["launch_intents"][-1]["closed"]
    device.app = "HW Verify Counter"
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device)
    assert report["error"]["code"] == "recovery_app_ownership"
    assert device.calls[len(before):] == ["claim", "release"]


def test_contradictory_absence_proof_blocks_recovery_before_lease(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "install_started")
    checkpoint["setup"]["remote"]["rpc_status"] = 0
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device)
    assert report["error"]["code"] == "recovery_absence_unproven"
    assert device.calls == before


def test_durable_install_event_requires_intent_in_checkpoint(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "install_started")
    del checkpoint["setup"]["install_intent"]
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device, mutation_authorized=True)
    assert report["error"]["code"] == "recovery_intent_missing"
    assert device.calls == before


def test_store_can_prove_failed_install_intent_was_uncommitted(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "install_started")
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device, mutation_authorized=False)
    assert report["recovery_verdict"] == "CLEAN"
    assert device.calls == before


def test_lost_back_history_blocks_recovery_before_lease(tmp_path, spec):
    device = DurableDevice()
    checkpoint = interrupted(tmp_path, spec, device, "launch_finished")
    before = device.calls[:]
    report = recover(tmp_path, checkpoint, device, recovery_back_intents=1)
    assert report["error"]["code"] == "recovery_history_missing"
    assert device.calls == before
