"""Run fully validated declarative scenarios within one device lease."""

import hashlib
import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from .device import (
    APP_PATH, FIXTURE_ROOT, FIXTURE_ROOTS, MAX_FAP_BYTES, MAX_FIXTURE_BYTES, Device,
    _fap_name, _fixture_path,
)
from .errors import HarnessError


COMMANDS = ("help", "info", "device_info", "info device", "free", "free_blocks", "loader_info", "loader info")
KEYS = ("up", "down", "left", "right", "ok", "back")
KINDS = ("short", "long")
LOG_LEVELS = ("default", "error", "warn", "info", "debug", "trace")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}")
MAX_CASE_BYTES = 1_000_000
EVIDENCE_RESERVATION = ".capture-in-progress"


def stamp():
    return {"wall": datetime.now(timezone.utc).isoformat(), "monotonic_ns": time.monotonic_ns()}


def file_record(path, base):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "path": str(path.relative_to(base)),
        "sha256": digest,
        "size": path.stat().st_size,
    }


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def error_record(error):
    if isinstance(error, HarnessError):
        return error.as_dict()
    return {"code": type(error).__name__, "message": str(error)}


def _strict_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON member {key!r}")
        obj[key] = value
    return obj


def _invalid_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        _invalid_constant(value)
    return number


def _members(value, keys, label):
    if not isinstance(value, dict) or value.keys() != set(keys):
        raise ValueError(f"{label} must contain exactly {', '.join(keys)}")


def _choice(value, choices, label):
    if not isinstance(value, str) or value not in choices:
        raise ValueError(f"{label} must be one of {', '.join(choices)}")


def _number(value, minimum, maximum, label):
    if type(value) not in (float, int) or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be a number between {minimum} and {maximum}")


def _text(value, label, max_length=8192):
    if not isinstance(value, str) or not value.strip() or len(value) > max_length or "\0" in value:
        raise ValueError(f"{label} must be a nonempty string of at most {max_length} characters")


def _integer(value, minimum, maximum, label):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer between {minimum} and {maximum}")


def _app_path(remote):
    if not isinstance(remote, str) or APP_PATH.fullmatch(remote) is None:
        raise ValueError("remote must be a project-owned FAP path under /ext/apps/Tools")


def _fap_path(local):
    if local.suffix != ".fap" or not local.is_file():
        raise HarnessError("invalid_fap", "Local path must point to a regular .fap file")
    with local.open("rb") as stream:
        data = stream.read(MAX_FAP_BYTES + 1)
    if len(data) > MAX_FAP_BYTES:
        raise HarnessError("invalid_fap", "FAP exceeds the 8 MiB size limit")
    _fap_name(data)


ACTION_ARGS = {
    "probe": (),
    "command": ("name",),
    "logs": ("seconds", "level"),
    "screenshot": (),
    "press": ("key", "kind"),
    "install": ("local", "remote"),
    "launch": ("remote",),
    "close_app": (),
    "wait": ("seconds",),
}
FIXTURE_ACTION_ARGS = {
    "read_fixture": ("remote_path",),
    "write_new_fixture": ("remote_path", "hex"),
    "remove_fixture_file": ("remote_path", "expected_sha256"),
}
OUTPUT_ACTIONS = ("command", "logs")
FILE_CHECKS = ("file_hex", "file_sha256", "file_size")
V1_CHECKS = ("output_contains", "output_equals", "pixels", "counter_count")


def _fixture_hex(value, label):
    if (not isinstance(value, str) or len(value) > 2 * MAX_FIXTURE_BYTES
            or len(value) % 2 or re.fullmatch(r"[0-9a-fA-F]*", value) is None):
        raise ValueError(f"{label} must be even-length hex encoding at most {MAX_FIXTURE_BYTES} bytes")


def _fixture_sha256(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise ValueError(f"{label} must be a SHA-256 hex digest")


def _validate_action(step, case_dir, version, fixture_roots):
    _members(step, ("id", "action", "args"), "step")
    step_id, action, args = step["id"], step["action"], step["args"]
    if not isinstance(step_id, str) or IDENTIFIER.fullmatch(step_id) is None:
        raise ValueError("step id must be 1–64 ASCII letters, digits, hyphens or underscores")
    actions = ACTION_ARGS if version == 1 else ACTION_ARGS | FIXTURE_ACTION_ARGS
    if version == 3:
        actions = actions | {"observe_state": ("state_id", "pixels", "timeout_seconds", "poll_interval_seconds", "max_samples", "role")}
    _choice(action, actions, f"{step_id} action")
    _members(args, actions[action], f"{step_id} args")
    if action == "observe_state":
        _text(args["state_id"], "state id", 128)
        _validate_assertion({"step": "screen", "check": "pixels", "expected": args["pixels"]}, {"screen": ("screenshot", 0)}, 2)
        _number(args["timeout_seconds"], 1, 10, "observation timeout")
        _number(args["poll_interval_seconds"], .5, .5, "poll interval")
        _integer(args["max_samples"], 1, 20, "max samples")
        _choice(args["role"], ("precondition", "expectation"), "observation role")
    elif action == "command":
        _choice(args["name"], COMMANDS, f"{step_id} command")
    elif action == "logs":
        _number(args["seconds"], 0.1, 30 if version == 1 else 60, f"{step_id} seconds")
        _choice(args["level"], LOG_LEVELS, f"{step_id} log level")
    elif action == "press":
        _choice(args["key"], KEYS, f"{step_id} key")
        _choice(args["kind"], KINDS, f"{step_id} kind")
    elif action == "wait":
        _number(args["seconds"], 0, 3 if version == 1 else 60, f"{step_id} seconds")
    elif action in ("install", "launch"):
        _app_path(args["remote"])
        if action == "install":
            _text(args["local"], f"{step_id} local path", max_length=4096)
            _fap_path(case_dir / args["local"])
    elif action in FIXTURE_ACTION_ARGS:
        remote_path = _fixture_path(args["remote_path"], fixture_roots)
        if remote_path in fixture_roots:
            raise ValueError(f"{step_id} remote_path must name a file under a fixture namespace")
        if action == "write_new_fixture":
            _fixture_hex(args["hex"], f"{step_id} hex")
        elif action == "remove_fixture_file":
            _fixture_sha256(args["expected_sha256"], f"{step_id} expected_sha256")


def _validate_assertion(assertion, steps, version):
    _members(assertion, ("step", "check", "expected"), "assertion")
    step, check, expected = assertion["step"], assertion["check"], assertion["expected"]
    _choice(step, steps, "assertion step")
    checks = V1_CHECKS if version == 1 else (*V1_CHECKS, *FILE_CHECKS, "screen_region_equals")
    if version == 3:
        checks = (*checks, "state_matches")
    _choice(check, checks, "assertion check")
    action, position = steps[step]
    if check == "state_matches":
        if action != "observe_state" or expected is not True:
            raise ValueError("state_matches requires observe_state and expected true")
    elif check.startswith("output_"):
        if action not in OUTPUT_ACTIONS:
            raise ValueError(f"{check} requires an output-producing step")
        _text(expected, "expected output")
    elif check in FILE_CHECKS:
        if action != "read_fixture":
            raise ValueError(f"{check} requires a read_fixture step")
        if check == "file_hex":
            _fixture_hex(expected, "expected file hex")
        elif check == "file_sha256":
            _fixture_sha256(expected, "expected file SHA-256")
        else:
            _integer(expected, 0, MAX_FIXTURE_BYTES, "expected file size")
    elif action != "screenshot":
        raise ValueError(f"{check} requires a screenshot step")
    elif check == "screen_region_equals":
        _members(expected, ("step", "x", "y", "width", "height"), "screen region")
        _choice(expected["step"], steps, "reference screenshot step")
        reference_action, reference_position = steps[expected["step"]]
        if reference_action != "screenshot" or reference_position >= position:
            raise ValueError("screen region reference must be an earlier screenshot step")
        _integer(expected["x"], 0, 127, "region x")
        _integer(expected["y"], 0, 63, "region y")
        _integer(expected["width"], 1, 128 - expected["x"], "region width")
        _integer(expected["height"], 1, 64 - expected["y"], "region height")
    elif check == "counter_count":
        _integer(expected, 0, 8, "expected counter value")
    else:
        if not isinstance(expected, list) or not 1 <= len(expected) <= 8192:
            raise ValueError("pixels requires a nonempty list of at most 8192 pixel checks")
        seen = set()
        for pixel in expected:
            _members(pixel, ("x", "y", "value"), "pixel")
            _integer(pixel["x"], 0, 127, "pixel x")
            _integer(pixel["y"], 0, 63, "pixel y")
            if type(pixel["value"]) is not int or pixel["value"] not in (0, 255):
                raise ValueError("pixel value must be 0 (black) or 255 (white)")
            coordinate = (pixel["x"], pixel["y"])
            if coordinate in seen:
                raise ValueError(f"duplicate pixel coordinate {coordinate}")
            seen.add(coordinate)


def _parse_case(raw, case_dir, *, fixture_roots=None):
    if len(raw) > MAX_CASE_BYTES:
        raise ValueError("case is larger than 1 MB")
    case = json.loads(
        raw.decode("utf-8"), object_pairs_hook=_strict_object,
        parse_constant=_invalid_constant, parse_float=_finite_float,
    )
    _members(case, ("version", "name", "steps", "assertions"), "case")
    version = case["version"]
    _integer(version, 1, 3, "case version")
    _text(case["name"], "case name", max_length=128)
    max_steps, max_assertions = (100, 200) if version == 1 else (500, 500)
    if version == 3:
        max_steps, max_assertions = 120, 500
    if not isinstance(case["steps"], list) or not 1 <= len(case["steps"]) <= max_steps:
        raise ValueError(f"case must have between 1 and {max_steps} steps")
    if not isinstance(case["assertions"], list) or len(case["assertions"]) > max_assertions:
        raise ValueError(f"case assertions must be a list of at most {max_assertions} assertions")
    if fixture_roots is None:
        fixture_roots = FIXTURE_ROOTS
    else:
        fixture_roots = tuple(fixture_roots)
        if any(not isinstance(root, str) or not FIXTURE_ROOT.fullmatch(root) for root in fixture_roots):
            raise ValueError("expected canonical /ext/apps_data/hw_verify_ fixture roots")
        fixture_roots = frozenset(fixture_roots)
    steps = {}
    screenshot_names = set()
    durations = []
    for position, step in enumerate(case["steps"]):
        _validate_action(step, case_dir, version, fixture_roots)
        if step["id"] in steps:
            raise ValueError(f"duplicate step id {step['id']}")
        steps[step["id"]] = (step["action"], position)
        if version >= 2 and step["action"] in ("screenshot", "observe_state"):
            name = step["id"].lower()
            if name in screenshot_names:
                raise ValueError(f"duplicate screenshot artifact name for step {step['id']}")
            screenshot_names.add(name)
        if step["action"] in ("wait", "logs"):
            durations.append(step["args"]["seconds"])
    if version == 2 and math.fsum(durations) > 600:
        raise ValueError("case wait and log durations must total at most 600 seconds")
    if version == 3:
        observations = [s for s in case["steps"] if s["action"] == "observe_state"]
        if sum(s["args"]["max_samples"] for s in observations) > 120:
            raise ValueError("case observations exceed 120 samples")
        if math.fsum(durations + [s["args"]["timeout_seconds"] for s in observations]) > 120:
            raise ValueError("case waits and observations exceed 120 seconds")
        if sum(s["action"] == "press" for s in case["steps"]) > 32:
            raise ValueError("case exceeds 32 button presses")
    for assertion in case["assertions"]:
        _validate_assertion(assertion, steps, version)
    return case


def _pixel_match(path, points):
    with Image.open(path, formats=["PNG"]) as image:
        if image.size != (128, 64):
            raise ValueError("observation screenshot must be 128 by 64 pixels")
        pixels = image.convert("RGB")
        return all(pixels.getpixel((p["x"], p["y"])) == (p["value"],) * 3 for p in points)


def _observe_state(device, args, screenshot):
    """Acquire fresh guarded frames; retain partial evidence even on acquisition failure."""
    directory = screenshot.parent / "observations" / screenshot.stem
    directory.mkdir(parents=True, exist_ok=False)
    samples = []
    started = time.monotonic()
    deadline = started + args["timeout_seconds"]
    matched = False
    for index in range(args["max_samples"]):
        if index and time.monotonic() >= deadline:
            break
        sample = {"index": index, "started": stamp()}
        samples.append(sample)
        try:
            guard = getattr(device, "guard_observation", None)
            if guard is None:
                raise HarnessError("observation_ownership", "Observation requires a verification-owned app session")
            guard()
            path = directory / f"sample-{index:03d}.png"
            if path.exists():
                raise ValueError("observation artifact already exists")
            sample["result"] = device.screenshot(path)
            require_ok(sample["result"])
            if not path.is_file() or path.is_symlink():
                raise ValueError("observation did not acquire a new screenshot")
            guard()
            sample["artifact"] = file_record(path, screenshot.parent)
            if time.monotonic() > deadline:
                raise HarnessError("observation_deadline", "Screenshot acquisition exceeded the observation deadline")
            matched = _pixel_match(path, args["pixels"])
            sample.update(status="OK", matched=matched)
        except Exception as exc:
            sample.update(status="ERROR", error=error_record(exc))
            raise
        finally:
            sample["finished"] = stamp()
            write_json(directory / "samples.json", {"state_id": args["state_id"], "samples": samples})
        if matched:
            break
        remaining = deadline - time.monotonic()
        if index + 1 < args["max_samples"] and remaining > 0:
            time.sleep(min(args["poll_interval_seconds"], remaining))
    result = {"status": "ok", "state_id": args["state_id"], "matched": matched,
              "samples": samples, "elapsed_seconds": time.monotonic() - started}
    if not matched and args["role"] == "precondition":
        raise HarnessError("navigation_precondition", "Navigation precondition was not observed", details=result)
    return result


def _perform(device, action, args, screenshot, case_dir):
    if action == "observe_state":
        return _observe_state(device, args, screenshot)
    if action == "screenshot":
        return device.screenshot(screenshot)
    if action == "install":
        return device.install(case_dir / args["local"], args["remote"])
    if action == "launch":
        return device.launch(args["remote"])
    if action == "wait":
        time.sleep(args["seconds"])
        return {"status": "ok", "seconds": args["seconds"]}
    if action == "write_new_fixture":
        return device.write_new_fixture(args["remote_path"], bytes.fromhex(args["hex"]))
    method = "capture_logs" if action == "logs" else action
    return getattr(device, method)(**args)


def require_ok(result):
    if not isinstance(result, dict) or result.get("status") != "ok":
        raise ValueError(f"device operation did not report success: {result!r}")


def _fixture_bytes(entry, evidence_dir):
    raw = entry["result"].get("raw")
    if not isinstance(raw, dict) or not isinstance(raw.get("path"), str):
        raise ValueError("read_fixture did not report a raw artifact path")
    path = evidence_dir / raw["path"]
    new_artifacts = {evidence_dir / record["path"] for record in entry["artifacts"]}
    if path not in new_artifacts or path.resolve() != path:
        raise ValueError("read_fixture did not produce a new raw artifact inside the evidence directory")
    with path.open("rb") as stream:
        data = stream.read(MAX_FIXTURE_BYTES + 1)
    if len(data) > MAX_FIXTURE_BYTES:
        raise ValueError("read_fixture raw artifact exceeds the fixture size limit")
    return data


def _assertion_observation(assertion, entry, evidence_dir):
    check, expected = assertion["check"], assertion["expected"]
    if check == "state_matches":
        samples = entry["result"].get("samples", [])
        if not samples or any(sample.get("status") != "OK" for sample in samples):
            raise ValueError("state assertion requires successful fresh acquisitions")
        acquired = {record["path"]: record for record in entry["artifacts"]}
        matched = False
        for sample in samples:
            artifact = sample["artifact"]
            if acquired.get(artifact["path"]) != artifact:
                raise ValueError("state sample is not a fresh step artifact")
            path = evidence_dir / artifact["path"]
            if file_record(path, evidence_dir) != artifact:
                raise ValueError("state sample artifact changed")
            matched |= _pixel_match(path, entry["args"]["pixels"])
        return matched, {"state_id": entry["args"]["state_id"], "matched": matched, "samples": len(samples)}
    if check.startswith("output_"):
        observed = entry["result"].get("output")
        if not isinstance(observed, str):
            raise ValueError("asserted step did not return textual output")
        matched = expected in observed if check == "output_contains" else expected == observed
        return matched, observed
    if check in FILE_CHECKS:
        data = _fixture_bytes(entry, evidence_dir)
        if check == "file_hex":
            return data.hex() == expected.lower(), data.hex()
        if check == "file_sha256":
            observed = hashlib.sha256(data).hexdigest()
            return observed == expected.lower(), observed
        return len(data) == expected, len(data)

    with Image.open(evidence_dir / f"{entry['id']}.png", formats=["PNG"]) as image:
        if image.size != (128, 64):
            return False, {"image_size": list(image.size)}
        pixels = image.convert("RGB")
    if check == "pixels":
        actual = [
            {"x": point["x"], "y": point["y"], "rgb": pixels.getpixel((point["x"], point["y"]))}
            for point in expected
        ]
        return all(point["rgb"] == (target["value"],) * 3 for point, target in zip(actual, expected)), actual
    if check == "screen_region_equals":
        x, y = expected["x"], expected["y"]
        box = (x, y, x + expected["width"], y + expected["height"])
        with Image.open(evidence_dir / f"{expected['step']}.png", formats=["PNG"]) as image:
            if image.size != (128, 64):
                return False, {"reference_image_size": list(image.size)}
            reference = image.convert("RGB").crop(box).tobytes()
        current = pixels.crop(box).tobytes()
        return current == reference, {
            "sha256": hashlib.sha256(current).hexdigest(),
            "reference_sha256": hashlib.sha256(reference).hexdigest(),
        }

    background = pixels.getpixel((14, 40))
    foreground = pixels.getpixel((4, 35))
    borders = [pixels.getpixel((4 + 15 * index, 35)) for index in range(8)]
    centers = [pixels.getpixel((9 + 15 * index, 40)) for index in range(8)]
    expected_centers = [foreground] * expected + [background] * (8 - expected)
    matched = foreground != background and all(border == foreground for border in borders)
    return matched and centers == expected_centers, {
        "background": background, "foreground": foreground, "borders": borders, "centers": centers,
    }


def _artifacts(directory):
    return {
        path for path in directory.rglob("*")
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(directory)
    }


def prepare_evidence(path):
    directory = Path(path).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    reservation = directory / EVIDENCE_RESERVATION
    try:
        reservation.mkdir()
    except FileExistsError as exc:
        raise ValueError(f"evidence directory is already reserved: {directory}") from exc
    if any(entry != reservation for entry in directory.iterdir()):
        reservation.rmdir()
        raise ValueError(f"evidence directory must be empty: {directory}")
    return directory


def finish_evidence(path, report):
    write_json(path, report)
    (path.parent / EVIDENCE_RESERVATION).rmdir()


def execute_steps(case, device, evidence_dir, case_dir, report, *, observer=None):
    """Execute a prevalidated case on a claimed device, recording each outcome."""
    evidence_dir = Path(evidence_dir).resolve()
    steps = report.setdefault("steps", [])
    assertions = report.setdefault("assertions", [])
    checks_by_step = {}
    for assertion in case["assertions"]:
        checks_by_step.setdefault(assertion["step"], []).append(assertion)
    for step in case["steps"]:
        entry = {**step, "started": stamp()}
        steps.append(entry)
        if observer is not None:
            entry["status"] = "STARTED"
            observer("step_started", report)
        before = _artifacts(evidence_dir)
        screenshot = evidence_dir / f"{step['id']}.png"
        try:
            before_step = getattr(device, "before_step", None)
            if before_step is not None:
                before_step(step, entry)
            entry["result"] = _perform(device, step["action"], step["args"], screenshot, case_dir)
            require_ok(entry["result"])
            if step["action"] == "screenshot" and screenshot not in _artifacts(evidence_dir) - before:
                raise ValueError("screenshot did not produce a new PNG artifact")
            after_step = getattr(device, "after_step", None)
            if after_step is not None:
                after_step(step, entry)
            entry["status"] = "OK"
        except Exception as exc:
            entry.update(status="ERROR", error=error_record(exc))
            raise
        except KeyboardInterrupt:
            entry.update(status="ERROR", error={"code": "cancelled", "message": "step interrupted"})
            raise
        finally:
            entry["finished"] = stamp()
            entry["artifacts"] = [
                file_record(path, evidence_dir) for path in sorted(_artifacts(evidence_dir) - before)
            ]
            if observer is not None:
                observer("step_finished", report)
        failed = False
        for assertion in checks_by_step.get(step["id"], ()):
            check = {**assertion, "checked": stamp()}
            assertions.append(check)
            try:
                matched, observed = _assertion_observation(assertion, entry, evidence_dir)
                check.update(status="PASS" if matched else "FAIL", observed=observed)
                failed |= not matched
            except Exception as exc:
                check.update(status="ERROR", error=error_record(exc))
                raise
        if failed:
            return


def run_case(case_path, evidence_dir, *, port=None, timeout=5, device_factory=None):
    """Validate the whole case, then return and persist a JSON-compatible receipt."""
    case_path = Path(case_path).resolve()
    evidence_dir = prepare_evidence(evidence_dir)
    report = {
        "status": "ERROR", "verdict": "error", "started": stamp(), "device": None,
        "steps": [], "assertions": [], "cleanup_errors": [],
        "connection": {"before": "unclaimed", "after": "unclaimed"},
    }
    session = None
    try:
        _number(timeout, 0.1, 60, "timeout")
        if not case_path.is_file():
            raise ValueError("case path must be a regular file")
        with case_path.open("rb") as source:
            raw = source.read(MAX_CASE_BYTES + 1)
        if len(raw) > MAX_CASE_BYTES:
            raise ValueError("case is larger than 1 MB")
        saved_case = evidence_dir / "case.json"
        saved_case.write_bytes(raw)
        report["case"] = {"source": str(case_path), **file_record(saved_case, evidence_dir)}
        case = _parse_case(raw, case_path.parent)
        report["case"]["name"] = case["name"]
        initial_files = _artifacts(evidence_dir)
        session = (device_factory or Device)(port, evidence_dir, timeout=timeout)
        with session as device:
            report["connection"]["after"] = "claimed"
            try:
                report["probe"] = device.probe()
                require_ok(report["probe"])
                report["device"] = report["probe"].get("identity", report["probe"])
            finally:
                report["probe_artifacts"] = [
                    file_record(path, evidence_dir) for path in sorted(_artifacts(evidence_dir) - initial_files)
                ]
            execute_steps(case, device, evidence_dir, case_path.parent, report)
        if any(check["status"] == "FAIL" for check in report["assertions"]):
            report.update(status="FAIL", verdict="fail")
        elif report["assertions"]:
            report.update(status="PASS", verdict="pass")
        else:
            report.update(status="OBSERVATION", verdict="not_run")
    except Exception as exc:
        report["error"] = error_record(exc)
    except KeyboardInterrupt:
        report["error"] = {"code": "cancelled", "message": "case interrupted"}
    finally:
        if session is not None:
            report["cleanup_errors"] = list(getattr(session, "cleanup_errors", ()))
            report["session_events"] = list(getattr(session, "session_events", ()))
            if report["connection"]["after"] == "claimed" or any(
                event.get("event") == "released" for event in report["session_events"]
            ):
                report["connection"]["after"] = "released"
            if report["cleanup_errors"]:
                report["connection"]["after"] = "cleanup_error"
                report.update(status="ERROR", verdict="error")
        report["finished"] = stamp()
        report["artifacts"] = [file_record(path, evidence_dir) for path in sorted(_artifacts(evidence_dir))]
        finish_evidence(evidence_dir / "report.json", report)
    return report
