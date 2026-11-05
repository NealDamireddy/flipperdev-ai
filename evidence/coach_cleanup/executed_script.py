"""Remove three temporary Coach FAPs matching pinned build receipts; keep repaired normal.

Run with a fresh --evidence-dir. Saved sessions are retained. No device-side writer
may run concurrently with this cleanup. The harness enforces an idle loader.
"""
import argparse
import hashlib
import json
from pathlib import Path

from flipper_hardware import HarnessError
from flipper_hardware.device import Device

ROOT = Path(__file__).resolve().parents[1]
BUILDS = ("baseline_normal_heartbeat", "baseline_failure_heartbeat", "repaired_failure_final")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = []
    for name in BUILDS:
        build = ROOT / "experiments/coach_watch/builds" / name
        fap = json.loads((build / "build.json").read_text())["fap"]
        if Path(fap["path"]).name != fap["path"]:
            raise ValueError("Invalid FAP basename in receipt")
        if hashlib.sha256((build / fap["path"]).read_bytes()).hexdigest() != fap["sha256"]:
            raise ValueError("Local FAP differs from build receipt")
        manifest.append({"path": "/ext/apps/Tools/" + fap["path"], "sha256": fap["sha256"]})
    out = args.evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "executed_script.py").write_bytes(Path(__file__).read_bytes())
    report = {"status": "RUNNING", "manifest": manifest, "removed": [],
              "retained": "/ext/apps/Tools/hw_verify_coach_fixed.fap", "application_data": "retained"}
    device = Device(None, out, timeout=8)
    try:
        with device:
            for item in manifest:
                report["removed"].append(device.uninstall(item["path"], item["sha256"]))
            report["loader"] = device.command("loader info")
        report["status"] = "PASS"
    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = exc.as_dict() if isinstance(exc, HarnessError) else str(exc)
        raise
    finally:
        report["session_events"] = device.session_events
        report["cleanup_errors"] = device.cleanup_errors
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"status": report["status"], "report": str(out / "report.json")}))


if __name__ == "__main__":
    main()
