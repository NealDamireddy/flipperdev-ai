"""Host-only Coach Watch experiment. Run one phase with a fresh evidence directory.

Screenshots require independent visual review; JSON assertions do not use OCR.
CLI log capture is a separate phase from RPC input and cannot observe every save.
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

from flipper_hardware.device import Device
from flipper_hardware.errors import HarnessError

ROOT = Path(__file__).resolve().parents[1]
SENTINEL = b"Flipper hardware harness Coach Watch controlled open-failure fixture v1\n"
SENTINEL_HASH = hashlib.sha256(SENTINEL).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", choices=["baseline", "repaired"])
    parser.add_argument("namespace", choices=["normal", "failure"])
    parser.add_argument("--fap", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    expected_fap = "hw_verify_coach_" + ("base" if args.revision == "baseline" else "fixed")
    expected_fap += "_fail.fap" if args.namespace == "failure" else ".fap"
    if args.fap.name != expected_fap:
        parser.error("FAP basename does not match the selected experiment variant")
    out = args.evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "executed_script.py").write_bytes(Path(__file__).read_bytes())
    report = {"revision": args.revision, "namespace": args.namespace,
              "purpose": "Public Coach Watch hardware persistence and save-failure experiment",
              "steps": [], "assertions": [], "status": "RUNNING",
              "log_limit": "CLI logging and RPC actions are separate; no claim of continuous save-event logs."}
    device = Device(None, out, timeout=8)

    def step(name, fn):
        result = fn()
        report["steps"].append({"id": name, "result": result})
        return result

    def check(name, condition, detail=None):
        report["assertions"].append({"id": name, "passed": bool(condition), "detail": detail})
        if not condition:
            raise AssertionError(name)

    def press(key):
        step("press_" + key, lambda: device.press(key))
        time.sleep(0.25)

    screens = {}

    def screen(name):
        screens[name] = screens.get(name, 0) + 1
        unique = name if screens[name] == 1 else name + "_" + str(screens[name])
        return step(unique, lambda: device.screenshot(out / (unique + ".png")))

    def listing(path):
        try:
            return step("list", lambda: device.list_fixture(path))["entries"]
        except HarnessError as exc:
            if exc.code == "rpc_status" and exc.details.get("rpc_status") == 7:
                report["steps"].append({"id": "list_absent", "path": path, "error": exc.as_dict()})
                return []
            raise

    def read(path):
        receipt = step("read", lambda: device.read_fixture(path))
        return Path(receipt["raw"]["path"]).read_bytes()

    def file_names(entries):
        # Firmware directory sizes can lag a just-closed write; read bytes for integrity.
        return sorted((x["name"], x["type"]) for x in entries)

    def sample():
        press("ok")
        logs = step("running_cli_logs", lambda: device.capture_logs(2, "debug"))
        check("running_heartbeat_logged", "CoachVerify" in logs["output"] and "running ms=" in logs["output"])
        press("right")
        time.sleep(0.6)
        press("ok")
        return screen("paused")

    def idle(name):
        state = step(name, lambda: device.command("loader info"))["parsed"]["application"]
        check(name, state is None, state)

    def inspect_session(before, path):
        after = listing(path)
        names = {x["name"] for x in after} - {x["name"] for x in before}
        check("exactly_one_new_session", len(names) == 1, sorted(names))
        name = next(iter(names))
        check("session_filename", bool(re.fullmatch(r"\d{8}_\d{6}\.txt", name)), name)
        data = read(path + "/" + name).decode()
        report["saved_session"] = {"name": name, "text": data}
        check("session_structure", bool(re.fullmatch(
            r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\ntotal \d\d:\d\d\.\d\d\nsplits 1\n1 \d\d:\d\d\.\d\d  lap \d\d:\d\d\.\d\d\n", data)), data)
        return after

    path = "/ext/apps_data/hw_verify_coach_" + args.namespace
    remote = "/ext/apps/Tools/" + args.fap.name
    try:
        with device:
            step("probe", device.probe)
            idle("initial_idle")
            step("install", lambda: device.install(args.fap.resolve(), remote))
            if args.namespace == "failure":
                if args.revision == "baseline":
                    step("create_fault", lambda: device.write_new_fixture(path, SENTINEL))
                check("fault_sentinel_verified", read(path) == SENTINEL)
                before = []
            else:
                before = listing(path)
            step("launch", lambda: device.launch(remote))
            initial = screen("initial")
            paused = sample()
            press("ok")
            time.sleep(1)
            reset = screen("after_reset")
            if args.namespace == "normal":
                after = inspect_session(before, path)
                check("successful_reset_returns_to_initial_screen", reset["raw"]["sha256"] == initial["raw"]["sha256"])
                press("back")
                idle("exit_idle")
            elif args.revision == "baseline":
                check("fault_still_present_after_reset", read(path) == SENTINEL)
                report["expected_behavior"] = "Failed save must retain elapsed time and split; see screenshots for baseline violation."
                check("baseline_display_changed", paused["raw"]["sha256"] != reset["raw"]["sha256"])
                check("baseline_failed_save_discarded_session", initial["raw"]["sha256"] == reset["raw"]["sha256"])
                sample()
                press("back")
                idle("baseline_exited_despite_failed_save")
                check("fault_still_present_after_exit", read(path) == SENTINEL)
                report["status"] = "BASELINE_BUG_REPRODUCED_PENDING_VISUAL_REVIEW"
            else:
                # Exact framebuffer data for timer/split rows survives the failed reset.
                def timer_region(s):
                    data = Path(s["raw"]["path"]).read_bytes()
                    return data[2 * 128:6 * 128]
                check("failed_reset_retains_timer_and_split", timer_region(paused) == timer_region(reset))
                press("back")
                failed_exit = screen("after_failed_exit")
                state = step("failed_exit_loader", lambda: device.command("loader info"))["parsed"]["application"]
                check("failed_exit_keeps_app_running", state == "Coach Verify Fixed Fail", state)
                check("failed_exit_retains_timer_and_split", timer_region(paused) == timer_region(failed_exit))
                check("fault_still_present_before_recovery", read(path) == SENTINEL)
                step("remove_own_fault", lambda: device.remove_fixture_file(path, SENTINEL_HASH))
                # Same paused app instance, no relaunch or process interruption.
                press("right")
                time.sleep(1)
                screen("after_retry_save")
                after = inspect_session(before, path)
                press("back")
                idle("recovered_exit_idle")
                check("exit_did_not_duplicate_save", file_names(listing(path)) == file_names(after))
            if args.namespace == "normal" or args.revision == "repaired":
                step("relaunch", lambda: device.launch(remote))
                press("up")
                selected = next(i for i, entry in enumerate(after) if entry["name"] == report["saved_session"]["name"])
                for _ in range(selected):
                    press("down")
                screen("reopened_history")
                press("ok")
                screen("reopened_detail")
                press("back")
                press("back")
                press("back")
                idle("final_idle")
                check("history_did_not_change_files", file_names(listing(path)) == file_names(after))
                check("saved_content_survived_relaunch", read(path + "/" + report["saved_session"]["name"]).decode() == report["saved_session"]["text"])
                report["status"] = "AUTOMATED_CHECKS_PASS_PENDING_VISUAL_REVIEW"
    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = exc.as_dict() if isinstance(exc, HarnessError) else {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        report["session_events"] = device.session_events
        report["cleanup_errors"] = device.cleanup_errors
        report["artifacts"] = [{"path": str(p.relative_to(out)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size} for p in sorted(out.rglob("*")) if p.is_file()]
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"status": report["status"], "assertions": len(report["assertions"]), "report": str(out / "report.json")}))


if __name__ == "__main__":
    main()
