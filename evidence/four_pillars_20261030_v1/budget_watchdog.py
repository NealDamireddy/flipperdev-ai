"""Watch only the submitted baseline job and cancel after two wall-clock hours."""
import json
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
receipt = json.loads((HERE / "submission.json").read_text())
name = receipt["name"]
assert name.startswith("projects/858144719257/locations/us-central1/customJobs/")
url = "https://us-central1-aiplatform.googleapis.com/v1/" + name
created = datetime.fromisoformat(receipt["createTime"].replace("Z", "+00:00"))
terminal = {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED"}
while True:
    try:
        token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
        headers = {"Authorization": "Bearer " + token}
        job = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30))
        (HERE / "job_latest.json").write_text(json.dumps(job, indent=2))
        elapsed = (datetime.now(timezone.utc) - created).total_seconds()
        status = {"name": name, "state": job["state"], "elapsed_wall_seconds": elapsed,
                  "estimated_compute_usd_upper_bound": elapsed / 3600 * 5.835419,
                  "wall_clock_cancel_after_seconds": 7200}
        if job["state"] in terminal:
            status["terminal_verified"] = True
            (HERE / "monitor_status.json").write_text(json.dumps(status, indent=2))
            print(json.dumps(status), flush=True)
            break
        if elapsed >= 7200 and job["state"] != "JOB_STATE_CANCELLING":
            request = urllib.request.Request(url + ":cancel", data=b"{}",
                headers={**headers, "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=30) as response:
                response.read()
            status["budget_cancellation_requested"] = True
        (HERE / "monitor_status.json").write_text(json.dumps(status, indent=2))
        print(json.dumps(status), flush=True)
    except Exception as error:
        print(json.dumps({"monitor_error": type(error).__name__, "message": str(error)[:250]}), flush=True)
    time.sleep(30)
