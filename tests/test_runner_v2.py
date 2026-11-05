import hashlib
import json

import pytest
from PIL import Image

from flipper_hardware.errors import HarnessError
from flipper_hardware.runner import _parse_case, execute_steps, run_case


DEFAULT_PATH = "/ext/apps_data/hw_verify_coach_normal/state.bin"
OPT_IN_ROOT = "/ext/apps_data/hw_verify_timer"
OPT_IN_PATH = OPT_IN_ROOT + "/state.bin"
EXPECTED = b"\x00\xab"
EXPECTED_SHA = hashlib.sha256(EXPECTED).hexdigest()


def step(step_id, action, **args):
    return {"id": step_id, "action": action, "args": args}


def check(step_id, property_name, expected):
    return {"step": step_id, "check": property_name, "expected": expected}


def raw_case(steps, assertions=(), *, version=2):
    return json.dumps({
        "version": version, "name": "declarative fixture",
        "steps": steps, "assertions": list(assertions),
    }).encode()


def run(tmp_path, raw, factory):
    path = tmp_path / "case.json"
    path.write_bytes(raw)
    return run_case(path, tmp_path / "evidence", device_factory=factory)


class FixtureDevice:
    data = EXPECTED
    artifact_mode = "fresh"

    def __init__(self, port, evidence_dir, timeout):
        self.evidence_dir = evidence_dir
        self.files = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def probe(self):
        if self.artifact_mode == "stale":
            (self.evidence_dir / "fixture.bin").write_bytes(EXPECTED)
        return {"status": "ok"}

    def read_fixture(self, remote_path):
        assert remote_path in (DEFAULT_PATH, OPT_IN_PATH)
        path = self.evidence_dir / "fixture.bin"
        if self.artifact_mode == "missing_remote":
            raise HarnessError("rpc_status", "Fixture path does not exist")
        if self.artifact_mode == "fresh":
            path.write_bytes(self.files.get(remote_path, self.data))
        # Intentionally forge metadata. The assertion must inspect the file.
        return {"status": "ok", "raw": {"path": str(path), "sha256": EXPECTED_SHA, "bytes": 2},
                "sha256": EXPECTED_SHA, "bytes": 2}

    def write_new_fixture(self, remote_path, data):
        assert data == EXPECTED
        self.files[remote_path] = data
        return {"status": "ok"}

    def remove_fixture_file(self, remote_path, expected_sha256):
        assert hashlib.sha256(self.files.pop(remote_path)).hexdigest() == expected_sha256
        return {"status": "ok"}


def file_checks():
    return [
        check("read", "file_hex", "00AB"),
        check("read", "file_sha256", EXPECTED_SHA.upper()),
        check("read", "file_size", 2),
    ]


def test_v2_shared_executor_supports_opt_in_fixture_lifecycle(tmp_path):
    raw = raw_case([
        step("write", "write_new_fixture", remote_path=OPT_IN_PATH, hex="00AB"),
        step("read", "read_fixture", remote_path=OPT_IN_PATH),
        step("remove", "remove_fixture_file", remote_path=OPT_IN_PATH, expected_sha256=EXPECTED_SHA),
    ], file_checks())
    with pytest.raises(HarnessError, match="configured fixture namespace"):
        _parse_case(raw, tmp_path)
    case = _parse_case(raw, tmp_path, fixture_roots=(OPT_IN_ROOT,))
    device = FixtureDevice(None, tmp_path, 5)
    report = {}
    assert execute_steps(case, device, tmp_path, tmp_path, report) is None
    assert [entry["status"] for entry in report["steps"]] == ["OK", "OK", "OK"]
    assert [entry["status"] for entry in report["assertions"]] == ["PASS", "PASS", "PASS"]
    assert device.files == {}
    read = report["steps"][1]
    assert read["started"]["monotonic_ns"] <= read["finished"]["monotonic_ns"]
    assert read["artifacts"] == [{"path": "fixture.bin", "sha256": EXPECTED_SHA, "size": 2}]


def test_wrong_bytes_fail_even_when_receipt_matches_and_stop_later_steps(tmp_path):
    class WrongBytes(FixtureDevice):
        data = b"wrong"

    report = run(tmp_path, raw_case([
        step("read", "read_fixture", remote_path=DEFAULT_PATH), step("later", "probe"),
    ], file_checks()), WrongBytes)
    assert report["status"] == "FAIL"
    assert [entry["id"] for entry in report["steps"]] == ["read"]
    assert [entry["status"] for entry in report["assertions"]] == ["FAIL", "FAIL", "FAIL"]
    assert [entry["observed"] for entry in report["assertions"]] == [
        b"wrong".hex(), hashlib.sha256(b"wrong").hexdigest(), 5,
    ]


@pytest.mark.parametrize("mode", ["missing_remote", "missing_artifact", "stale"])
def test_missing_remote_or_fresh_evidence_cannot_pass(tmp_path, mode):
    class Unavailable(FixtureDevice):
        artifact_mode = mode

    report = run(tmp_path, raw_case([
        step("read", "read_fixture", remote_path=DEFAULT_PATH),
    ], file_checks()), Unavailable)
    assert report["status"] == "ERROR"
    if mode == "missing_remote":
        assert report["steps"][0]["error"]["code"] == "rpc_status"
        assert report["assertions"] == []
    else:
        assert report["assertions"][0]["status"] == "ERROR"
        assert "new raw artifact" in report["assertions"][0]["error"]["message"]


def region(reference, **coords):
    return {"step": reference, "x": 4, "y": 5, "width": 2, "height": 3, **coords}


@pytest.mark.parametrize(("point", "status"), [((6, 5), "PASS"), ((5, 7), "FAIL")])
def test_region_uses_png_pixels_and_ignores_changes_outside_the_region(tmp_path, point, status):
    class ScreenDevice(FixtureDevice):
        def screenshot(self, path):
            image = Image.new("RGB", (128, 64), "white")
            if path.stem == "second":
                image.putpixel(point, (0, 0, 0))
            image.save(path)
            return {"status": "ok", "sha256": "same-in-both-receipts"}

    report = run(tmp_path, raw_case([
        step("first", "screenshot"), step("second", "screenshot"),
    ], [check("second", "screen_region_equals", region("first"))]), ScreenDevice)
    assert report["status"] == status
    assert report["steps"][0]["artifacts"] != report["steps"][1]["artifacts"]


def unopened(*args, **kwargs):
    pytest.fail("invalid case opened the device")


@pytest.mark.parametrize(("assertion", "message"), [
    (check("first", "screen_region_equals", region("second")), "earlier screenshot"),
    (check("second", "screen_region_equals", region("second")), "earlier screenshot"),
    (check("second", "screen_region_equals", region("probe")), "earlier screenshot"),
    (check("second", "screen_region_equals", region("first", x=127)), "region width"),
    (check("second", "screen_region_equals", region("first", height=True)), "region height"),
    (check("second", "file_size", 0), "requires a read_fixture step"),
])
def test_invalid_assertions_are_rejected_before_device_access(tmp_path, assertion, message):
    report = run(tmp_path, raw_case([
        step("probe", "probe"), step("first", "screenshot"), step("second", "screenshot"),
    ], [assertion]), unopened)
    assert report["status"] == "ERROR"
    assert message in report["error"]["message"]
    assert report["steps"] == []


@pytest.mark.parametrize(("invalid", "message"), [
    (step("file", "read_fixture", remote_path=DEFAULT_PATH + "/../escaped"), "canonical path"),
    (step("file", "read_fixture", remote_path=DEFAULT_PATH.rsplit("/", 1)[0]), "name a file"),
    (step("file", "read_fixture", remote_path=DEFAULT_PATH, extra=1), "contain exactly"),
    (step("file", "write_new_fixture", remote_path=DEFAULT_PATH, hex="aa bb"), "even-length hex"),
    (step("file", "write_new_fixture", remote_path=DEFAULT_PATH, hex="00" * 65537), "65536 bytes"),
    (step("file", "remove_fixture_file", remote_path=DEFAULT_PATH, expected_sha256="ab"), "SHA-256"),
    (step("wait", "wait", seconds=61), "between 0 and 60"),
    (step("logs", "logs", seconds=61, level="info"), "between 0.1 and 60"),
])
def test_invalid_actions_are_rejected_before_device_access(tmp_path, invalid, message):
    report = run(tmp_path, raw_case([step("probe", "probe"), invalid]), unopened)
    assert report["status"] == "ERROR"
    assert message in report["error"]["message"]


@pytest.mark.parametrize(("needle", "replacement", "message"), [
    (b'"version": 2', b'"version": 2, "version": 1', "duplicate JSON member"),
    (b'"seconds": 1', b'"seconds": 1e999', "invalid JSON constant"),
    (b'"seconds": 1', b'"seconds": NaN', "invalid JSON constant"),
])
def test_strict_json_before_device_access(tmp_path, needle, replacement, message):
    raw = raw_case([step("wait", "wait", seconds=1)]).replace(needle, replacement)
    report = run(tmp_path, raw, unopened)
    assert report["status"] == "ERROR"
    assert message in report["error"]["message"]


def test_v2_duration_budget_and_legacy_limits(tmp_path):
    waits = [step(f"wait-{i}", "wait", seconds=60) for i in range(9)]
    logs = step("logs", "logs", seconds=60, level="info")
    _parse_case(raw_case([*waits, logs]), tmp_path)
    with pytest.raises(ValueError, match="total at most 600 seconds"):
        _parse_case(raw_case([*waits, logs, step("extra", "wait", seconds=0.1)]), tmp_path)
    with pytest.raises(ValueError, match="between 0 and 3"):
        _parse_case(raw_case(waits, version=1), tmp_path)
    with pytest.raises(ValueError, match="between 0.1 and 30"):
        _parse_case(raw_case([logs], version=1), tmp_path)
    with pytest.raises(ValueError, match="action must be one of"):
        _parse_case(raw_case([step("read", "read_fixture", remote_path=DEFAULT_PATH)], version=1), tmp_path)


def test_v2_step_and_assertion_limits(tmp_path):
    steps = [step(f"screen-{i}", "screenshot") for i in range(500)]
    assertions = [check(entry["id"], "counter_count", 0) for entry in steps]
    _parse_case(raw_case(steps, assertions), tmp_path)
    with pytest.raises(ValueError, match="between 1 and 500 steps"):
        _parse_case(raw_case([*steps, step("extra", "probe")]), tmp_path)
    with pytest.raises(ValueError, match="at most 500 assertions"):
        _parse_case(raw_case(steps, [*assertions, assertions[0]]), tmp_path)


def test_v2_screenshot_names_cannot_alias_on_case_insensitive_filesystems(tmp_path):
    report = run(tmp_path, raw_case([
        step("Shot", "screenshot"), step("shot", "screenshot"),
    ]), unopened)
    assert report["status"] == "ERROR"
    assert "duplicate screenshot artifact name" in report["error"]["message"]


def test_v2_inherits_manifest_preflight_and_observation_verdict(tmp_path):
    (tmp_path / "bad.fap").write_bytes(b"\x7fELF" + bytes(52))
    report = run(tmp_path, raw_case([step(
        "install", "install", local="bad.fap", remote="/ext/apps/Tools/hw_verify_timer.fap",
    )]), unopened)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "invalid_fap"
    (tmp_path / "case.json").write_bytes(raw_case([step("probe", "probe")]))
    report = run_case(tmp_path / "case.json", tmp_path / "observation", device_factory=FixtureDevice)
    assert (report["status"], report["verdict"]) == ("OBSERVATION", "not_run")
