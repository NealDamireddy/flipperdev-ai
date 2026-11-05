"""Recover and clean a Pomodoro campaign using a previously verified install receipt.

Only the exact archived FAP and sole isolated config filename are eligible.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

from flipper_hardware.device import Device
from flipper_hardware import HarnessError

REMOTE = "/ext/apps/Tools/hw_verify_pomodoro.fap"
DATA = "/ext/apps_data/hw_verify_pomodoro"
TITLE = "Pomodoro Verify"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-report", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    previous = json.loads(args.from_report.read_text())
    installs = [s["result"] for s in previous["steps"] if s["id"] == "install"]
    absent = any(a["id"] == "namespace_initially_absent" and a["passed"] for a in previous["assertions"])
    if not absent or len(installs) != 1 or installs[0]["remote_path"] != REMOTE or not installs[0]["verified"]:
        raise ValueError("Missing verified installation and namespace ownership evidence")
    expected = installs[0]["sha256"]
    out = args.evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "executed_script.py").write_bytes(Path(__file__).read_bytes())
    report = {"status": "RUNNING", "from_report": str(args.from_report.resolve()),
              "from_report_sha256": hashlib.sha256(args.from_report.read_bytes()).hexdigest(), "steps": []}
    device = Device(None, out, timeout=8, fixture_roots=(DATA,))

    def step(name, fn):
        result = fn()
        report["steps"].append({"id": name, "result": result})
        return result

    try:
        with device:
            state = step("loader", lambda: device.command("loader info"))["parsed"]["application"]
            if state is not None:
                if state != TITLE:
                    raise RuntimeError("Unrelated app running")
                content = device._enter_rpc().download(REMOTE, 128 * 1024)
                observed = device._save("verified-installed-fap.bin", content)
                report["installed_binary"] = observed
                if observed["sha256"] != expected:
                    raise RuntimeError("Installed app changed; refusing navigation")
                for _ in range(4):
                    state = step("loader", lambda: device.command("loader info"))["parsed"]["application"]
                    if state is None:
                        break
                    if state != TITLE:
                        raise RuntimeError("Unrelated app running")
                    step("back", lambda: device.press("back"))
                    time.sleep(0.4)
            if step("idle", lambda: device.command("loader info"))["parsed"]["application"] is not None:
                raise RuntimeError("App did not exit")
            try:
                entries = step("list", lambda: device.list_fixture(DATA))["entries"]
            except HarnessError as exc:
                if exc.code != "rpc_status" or exc.details.get("rpc_status") != 7:
                    raise
                entries = []
            if any(e["name"] != "pomodoro_timer.conf" or e["type"] != "file" for e in entries):
                raise RuntimeError("Unexpected test data; refusing removal")
            for entry in entries:
                path = DATA + "/" + entry["name"]
                read = step("read_config", lambda: device.read_fixture(path))
                step("remove_config", lambda: device.remove_fixture_file(path, read["sha256"]))
            step("remove_directory", lambda: device.remove_fixture_directory(DATA))
            step("uninstall", lambda: device.uninstall(REMOTE, expected))
        report["status"] = "PASS"
    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = exc.as_dict() if isinstance(exc, HarnessError) else str(exc)
        raise
    finally:
        report["session_events"] = device.session_events
        report["cleanup_errors"] = device.cleanup_errors
        report["artifacts"] = [{"path": str(p.relative_to(out)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size} for p in sorted(out.rglob("*")) if p.is_file()]
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"status": report["status"], "report": str(out / "report.json")}))


if __name__ == "__main__":
    main()
