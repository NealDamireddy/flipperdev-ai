from copy import deepcopy

import pytest

from flipper_hardware.device import FIRMWARE_COMMIT
from test_verification import FILE, REMOTE, FakeDevice, ok, run, spec


class DurableDevice(FakeDevice):
    def __init__(self, *, uid="simulated-hardware", **kwargs):
        super().__init__(**kwargs)
        self.uid = uid

    def probe(self):
        return ok(identity={
            "hardware.uid": self.uid,
            "firmware.origin.fork": "Official",
            "firmware.version": "1.5.1",
            "firmware.commit.dirty": "false",
            "firmware.commit.hash": FIRMWARE_COMMIT,
            "firmware.api.major": "88",
            "firmware.api.minor": "2",
            "protobuf.version.major": "0",
            "protobuf.version.minor": "25",
        })


@pytest.mark.parametrize("event_to_fail,expected_app,expected_remote", [
    ("identity_proven", None, False),
    ("install_started", None, False),
    ("install_finished", None, True),
    ("launch_started", None, True),
    ("launch_finished", "HW Verify Counter", True),
    ("cleanup_back_started", "HW Verify Counter", True),
    ("cleanup_back_finished", None, True),
    ("cleanup_remove_file_started", None, True),
    ("cleanup_uninstall_started", None, True),
    ("cleanup_uninstall_finished", None, False),
])
def test_observer_failure_stops_hardware_work(tmp_path, spec, event_to_fail, expected_app, expected_remote):
    device = DurableDevice()
    events = []
    calls_at_failure = []

    def observe(event, report):
        events.append((event, deepcopy(report)))
        if event == event_to_fail:
            calls_at_failure[:] = device.calls
            raise OSError("journal unavailable")

    report = run(tmp_path, spec, device.factory, observer=observe)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "journal_failed"
    assert events[-1][0] == event_to_fail
    assert device.calls == calls_at_failure + ["release"]
    assert device.app == expected_app
    assert (REMOTE in device.remote) == expected_remote


def test_observer_receives_mutation_intent_before_actions(tmp_path, spec):
    device = DurableDevice()
    events = {}

    def observe(event, report):
        events.setdefault(event, []).append(deepcopy(report))
        if event == "launch_started":
            assert device.app is None
        if event == "cleanup_back_started":
            assert device.app == "HW Verify Counter"
        if event == "cleanup_remove_file_started":
            assert FILE in device.remote

    run(tmp_path, spec, device.factory, observer=observe)
    assert "install_intent" not in events["identity_proven"][0]["setup"]
    assert events["install_started"][0]["setup"]["install_intent"]["path"] == REMOTE
    assert events["install_finished"][0]["setup"]["install"]["verified"]
    assert events["step_started"][0]["steps"][0]["status"] == "STARTED"
    assert events["step_finished"][0]["steps"][0]["status"] == "OK"
    assert events["launch_started"][0]["setup"]["launch_intents"][0]["status"] == "STARTED"
    assert events["launch_finished"][0]["setup"]["launch_intents"][0]["status"] == "OK"
    assert events["cleanup_back_started"][0]["cleanup"]["actions"][0]["back_events"][0]["status"] == "STARTED"
    assert events["cleanup_back_finished"][0]["cleanup"]["actions"][0]["back_events"][0]["status"] == "OK"
    assert events["cleanup_uninstall_finished"][0]["cleanup"]["actions"][-1]["result"]["verified_absent"]
