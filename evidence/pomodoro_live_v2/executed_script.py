"""Real-device Flipp Pomodoro campaign with verified teardown and immutable evidence.

The app source is adapted only for isolated identifiers/storage and suppressed
global dolphin rewards. Timers use real time. Visual semantics require review.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from flipper_hardware import HarnessError
from flipper_hardware.device import Device

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = "/ext/apps_data/hw_verify_pomodoro"
CONFIG = DATA_ROOT + "/pomodoro_timer.conf"
REMOTE = "/ext/apps/Tools/hw_verify_pomodoro.fap"
TITLE = "Pomodoro Verify"
EXPECTED = bytes([1, 2, 3, 0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    build = ROOT / "experiments/flipp_pomodoro/builds/official_1_5_1_final"
    build_receipt = json.loads((build / "build.json").read_text())
    fap = build / "hw_verify_pomodoro.fap"
    digest = hashlib.sha256(fap.read_bytes()).hexdigest()
    if digest != build_receipt["fap"]["sha256"]:
        raise ValueError("FAP differs from pinned build receipt")
    out = args.evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "executed_script.py").write_bytes(Path(__file__).read_bytes())
    report = {"status": "RUNNING", "steps": [], "assertions": [], "heap_observations": [],
              "fap_sha256": digest, "build": str(build), "visual_review": "pending",
              "log_coverage": "CLI windows only; RPC gestures create coverage gaps.",
              "cleanup": [], "teardown_errors": [], "started_at": time.time()}
    device = Device(None, out, timeout=8, fixture_roots=(DATA_ROOT,))
    owned_namespace = False
    installed = False
    install_attempted = False
    serial = 0

    def step(name, fn):
        start = time.monotonic()
        result = fn()
        report["steps"].append({"id": name, "monotonic_start": start,
                                "elapsed": time.monotonic() - start, "result": result})
        return result

    def check(name, passed, details=None):
        report["assertions"].append({"id": name, "passed": bool(passed), "details": details})
        if not passed:
            raise AssertionError(name)

    def press(key, count=1):
        for _ in range(count):
            step("press_" + key, lambda: device.press(key))
            time.sleep(0.12)

    def screenshot(name):
        nonlocal serial
        serial += 1
        time.sleep(0.3)
        return step(name, lambda: device.screenshot(out / f"screen_{serial:02d}_{name}.png"))

    def loader():
        return step("loader", lambda: device.command("loader info"))["parsed"]["application"]

    def close_owned():
        for _ in range(4):
            name = loader()
            if name is None:
                return
            if name != TITLE:
                raise RuntimeError("Unrelated app running; refusing navigation")
            press("back")
            time.sleep(0.3)
        check("app_exited", loader() is None)

    def read_config():
        receipt = step("read_config", lambda: device.read_fixture(CONFIG))
        return Path(receipt["raw"]["path"]).read_bytes(), receipt

    def replace_config(data):
        check("seed_requires_idle", loader() is None)
        _, receipt = read_config()
        step("remove_config", lambda: device.remove_fixture_file(CONFIG, receipt["sha256"]))
        step("seed_config", lambda: device.write_new_fixture(CONFIG, data))

    def launch():
        step("launch", lambda: device.launch(REMOTE))

    def heap(label):
        receipt = step("heap_" + label, lambda: device.command("free"))
        report["heap_observations"].append({"label": label, "output": receipt["output"]})

    try:
        with device:
            try:
                step("probe", device.probe)
                check("initial_idle", loader() is None)
                try:
                    step("preflight_namespace", lambda: device.list_fixture(DATA_ROOT))
                except HarnessError as exc:
                    if exc.code != "rpc_status" or exc.details.get("rpc_status") != 7:
                        raise
                    check("namespace_initially_absent", True)
                else:
                    raise RuntimeError("Experiment namespace already exists; refusing to alter it")
                owned_namespace = True
                remote_entry = step("preflight_fap_absence", lambda: device._enter_rpc().storage_stat(REMOTE))
                check("fap_initially_absent", remote_entry is None, remote_entry)
                install_attempted = True
                step("install", lambda: device.install(fap, REMOTE))
                installed = True
                heap("initial_idle")
                launch()
                screenshot("initial_timer")
                press("left")
                defaults = screenshot("default_settings")
                press("left", 26)  # 25 -> 1, with two lower-bound presses.
                press("down")
                press("left", 3)  # short 5 -> 2
                press("down")
                press("left", 27)  # long 30 -> 3
                press("down")
                press("left")  # Once -> Slide, real asynchronous transition.
                press("up", 3)
                configured = screenshot("configured_settings")
                press("ok")
                time.sleep(0.6)
                check("saved_exact_settings_and_lower_bound", read_config()[0] == EXPECTED)
                screenshot("configured_timer")
                press("left")
                press("right")
                screenshot("unsaved_edit")
                time.sleep(3)
                press("back")
                check("discard_keeps_saved_bytes", read_config()[0] == EXPECTED)
                press("left")
                reloaded = screenshot("discard_reloaded_settings")
                check("discard_restores_settings_screen", reloaded["raw"]["sha256"] == configured["raw"]["sha256"])
                press("back")
                screenshot("before_natural_expiry")

                # No RPC input during the real-time completion window. Capture in
                # bounded chunks so the host can report progress while running.
                logs = []
                for index in range(3):
                    logs.append(step(f"timer_logs_{index}", lambda: device.capture_logs(22, "debug"))["output"])
                check("natural_focus_completion_logged", "Focus stage completed" in "\n".join(logs))
                screenshot("after_natural_expiry")
                press("back")
                stats = screenshot("statistics_one_completed")
                press("left")
                about = screenshot("about")
                check("about_differs_from_statistics", about["raw"]["sha256"] != stats["raw"]["sha256"])
                press("left")
                stats_again = screenshot("statistics_restored")
                check("statistics_toggle_restores_screen", stats_again["raw"]["sha256"] == stats["raw"]["sha256"])
                press("right")
                screenshot("resumed_short_break")
                press("right")
                screenshot("manually_skipped_to_focus")
                press("right")
                screenshot("manually_skipped_focus_to_break")
                press("back")
                after_skip = screenshot("statistics_after_skip")
                check("skip_does_not_increment_completed_focus", after_skip["raw"]["sha256"] == stats["raw"]["sha256"])
                press("back")
                check("primary_run_exit_idle", loader() is None)
                check("settings_persist_after_exit", read_config()[0] == EXPECTED)
                heap("after_primary")

                for cycle in range(5):
                    launch()
                    press("left")
                    config = screenshot(f"relaunch_{cycle}_settings")
                    check(f"relaunch_{cycle}_settings_screen", config["raw"]["sha256"] == configured["raw"]["sha256"])
                    press("back")
                    for roundtrip in range(3):
                        press("back")  # statistics
                        if cycle == 0 and roundtrip == 0:
                            screenshot("cycle_statistics")
                        press("left")  # about
                        if cycle == 0 and roundtrip == 0:
                            screenshot("cycle_about")
                        press("right")  # timer
                        press("left")  # config
                        if cycle == 0 and roundtrip == 0:
                            screenshot("cycle_settings")
                        press("back")  # timer
                    close_owned()
                    check(f"cycle_{cycle}_idle", loader() is None)
                    check(f"cycle_{cycle}_settings_unchanged", read_config()[0] == EXPECTED)
                    heap(f"cycle_{cycle}_idle")

                replace_config(bytes([2, 3, 4]))
                launch()
                press("left")
                screenshot("legacy_three_byte_settings")
                press("ok")
                time.sleep(0.6)
                check("legacy_save_upgrades_to_four_bytes", read_config()[0] == bytes([2, 3, 4, 1]))
                close_owned()

                replace_config(bytes([99, 99]))
                launch()
                press("left")
                fallback = screenshot("truncated_settings_defaults")
                check("truncated_file_uses_default_screen", fallback["raw"]["sha256"] == defaults["raw"]["sha256"])
                press("back")
                close_owned()
                check("truncated_file_not_silently_rewritten", read_config()[0] == bytes([99, 99]))
                heap("final_before_cleanup")
                report["status"] = "AUTOMATED_CHECKS_PASS_PENDING_VISUAL_REVIEW"
            finally:
                primary_error = sys.exc_info()[1]

                def teardown(name, fn):
                    try:
                        fn()
                    except Exception as exc:
                        report["teardown_errors"].append({"operation": name,
                            "error": exc.as_dict() if isinstance(exc, HarnessError) else str(exc)})

                def cleanup_data():
                    if loader() is not None:
                        raise RuntimeError("Loader busy; retaining test data")
                    try:
                        listing = step("cleanup_listing", lambda: device.list_fixture(DATA_ROOT))["entries"]
                    except HarnessError as exc:
                        if exc.code != "rpc_status" or exc.details.get("rpc_status") != 7:
                            raise
                        listing = []
                    for entry in listing:
                        if entry["name"] != "pomodoro_timer.conf" or entry["type"] != "file":
                            raise RuntimeError("Unexpected namespace contents; refusing cleanup")
                        _, receipt = read_config()
                        report["cleanup"].append(step("cleanup_config", lambda: device.remove_fixture_file(CONFIG, receipt["sha256"])))
                    report["cleanup"].append(step("cleanup_directory", lambda: device.remove_fixture_directory(DATA_ROOT)))
                if installed:
                    teardown("close_app", close_owned)
                if owned_namespace:
                    teardown("remove_test_data", cleanup_data)
                if install_attempted:
                    # Also try after a failed install. A changed/partial FAP is
                    # retained and reported rather than deleted without a match.
                    teardown("uninstall", lambda: report["cleanup"].append(
                        step("uninstall", lambda: device.uninstall(REMOTE, digest))))
                teardown("final_idle", lambda: check("final_idle", loader() is None))
                if report["teardown_errors"] and primary_error is None:
                    raise RuntimeError("Experiment teardown failed; see teardown_errors")
    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = exc.as_dict() if isinstance(exc, HarnessError) else {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        report["session_events"] = device.session_events
        report["cleanup_errors"] = device.cleanup_errors
        report["finished_at"] = time.time()
        report["artifacts"] = [{"path": str(p.relative_to(out)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size} for p in sorted(out.rglob("*")) if p.is_file()]
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"status": report["status"], "assertions": len(report["assertions"]), "report": str(out / "report.json")}))


if __name__ == "__main__":
    main()
