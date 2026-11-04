"""Run fully validated declarative scenarios within one device lease."""

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from .device import APP_PATH, MAX_FAP_BYTES, Device, _fap_name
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
OUTPUT_ACTIONS = ("command", "logs")


def _validate_action(step, case_dir):
    _members(step, ("id", "action", "args"), "step")
    step_id, action, args = step["id"], step["action"], step["args"]
    if not isinstance(step_id, str) or IDENTIFIER.fullmatch(step_id) is None:
        raise ValueError("step id must be 1–64 ASCII letters, digits, hyphens or underscores")
    _choice(action, ACTION_ARGS, f"{step_id} action")
    _members(args, ACTION_ARGS[action], f"{step_id} args")
    if action == "command":
        _choice(args["name"], COMMANDS, f"{step_id} command")
    elif action == "logs":
        _number(args["seconds"], 0.1, 30, f"{step_id} seconds")
        _choice(args["level"], LOG_LEVELS, f"{step_id} log level")
    elif action == "press":
        _choice(args["key"], KEYS, f"{step_id} key")
        _choice(args["kind"], KINDS, f"{step_id} kind")
    elif action == "wait":
        _number(args["seconds"], 0, 3, f"{step_id} seconds")
    elif action in ("install", "launch"):
        _app_path(args["remote"])
        if action == "install":
            _text(args["local"], f"{step_id} local path", max_length=4096)
            _fap_path(case_dir / args["local"])


def _validate_assertion(assertion, steps):
    _members(assertion, ("step", "check", "expected"), "assertion")
    step, check, expected = assertion["step"], assertion["check"], assertion["expected"]
    _choice(step, steps, "assertion step")
    _choice(check, ("output_contains", "output_equals", "pixels", "counter_count"), "assertion check")
    if check.startswith("output_"):
        if steps[step] not in OUTPUT_ACTIONS:
            raise ValueError(f"{check} requires an output-producing step")
        _text(expected, "expected output")
    elif steps[step] != "screenshot":
        raise ValueError(f"{check} requires a screenshot step")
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


def _parse_case(raw, case_dir):
    case = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object, parse_constant=_invalid_constant)
    _members(case, ("version", "name", "steps", "assertions"), "case")
    _integer(case["version"], 1, 1, "case version")
    _text(case["name"], "case name", max_length=128)
    if not isinstance(case["steps"], list) or not 1 <= len(case["steps"]) <= 100:
        raise ValueError("case must have between 1 and 100 steps")
    if not isinstance(case["assertions"], list) or len(case["assertions"]) > 200:
        raise ValueError("case assertions must be a list of at most 200 assertions")
    steps = {}
    for step in case["steps"]:
        _validate_action(step, case_dir)
        if step["id"] in steps:
            raise ValueError(f"duplicate step id {step['id']}")
        steps[step["id"]] = step["action"]
    for assertion in case["assertions"]:
        _validate_assertion(assertion, steps)
    return case


def _perform(device, action, args, screenshot, case_dir):
    if action == "screenshot":
        return device.screenshot(screenshot)
    if action == "install":
        return device.install(case_dir / args["local"], args["remote"])
    if action == "launch":
        return device.launch(args["remote"])
    if action == "wait":
        time.sleep(args["seconds"])
        return {"status": "ok", "seconds": args["seconds"]}
    method = "capture_logs" if action == "logs" else action
    return getattr(device, method)(**args)


def require_ok(result):
    if not isinstance(result, dict) or result.get("status") != "ok":
        raise ValueError(f"device operation did not report success: {result!r}")


def _assertion_observation(assertion, entry, evidence_dir):
    check, expected = assertion["check"], assertion["expected"]
    if check.startswith("output_"):
        observed = entry["result"].get("output")
        if not isinstance(observed, str):
            raise ValueError("asserted step did not return textual output")
        matched = expected in observed if check == "output_contains" else expected == observed
        return matched, observed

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
            for step in case["steps"]:
                entry = {**step, "started": stamp()}
                report["steps"].append(entry)
                before = _artifacts(evidence_dir)
                screenshot = evidence_dir / f"{step['id']}.png"
                try:
                    entry["result"] = _perform(device, step["action"], step["args"], screenshot, case_path.parent)
                    require_ok(entry["result"])
                    if step["action"] == "screenshot" and screenshot not in _artifacts(evidence_dir) - before:
                        raise ValueError("screenshot did not produce a new PNG artifact")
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
                for assertion in case["assertions"]:
                    if assertion["step"] != step["id"]:
                        continue
                    check = {**assertion, "checked": stamp()}
                    report["assertions"].append(check)
                    try:
                        matched, observed = _assertion_observation(assertion, entry, evidence_dir)
                        check.update(status="PASS" if matched else "FAIL", observed=observed)
                    except Exception as exc:
                        check.update(status="ERROR", error=error_record(exc))
                        raise
                if any(check["status"] == "FAIL" for check in report["assertions"]):
                    break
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
