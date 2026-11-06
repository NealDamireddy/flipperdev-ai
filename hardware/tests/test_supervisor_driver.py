"""The fault driver must only choose the explicit idle-wire wait checkpoint."""

import importlib.util
import json
from pathlib import Path
import sqlite3


spec = importlib.util.spec_from_file_location(
    "supervisor_acceptance_driver",
    Path(__file__).parents[1] / "scripts" / "supervisor_acceptance.py",
)
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


def test_barrier_requires_latest_event_to_be_named_started_wait(tmp_path):
    job = tmp_path / "job"
    job.mkdir()
    with sqlite3.connect(job / "job.sqlite3") as conn:
        conn.execute("CREATE TABLE events(id INTEGER PRIMARY KEY,kind TEXT,number INTEGER,event TEXT,report TEXT)")
        report = {"steps": [{"id": "supervisor_recovery_window", "action": "wait", "status": "STARTED"}]}
        conn.execute("INSERT INTO events VALUES (1,'attempt',1,'step_started',?)", (json.dumps(report),))
    assert driver.barrier(tmp_path)["event_id"] == 1
    with sqlite3.connect(job / "job.sqlite3") as conn:
        report["steps"][-1]["status"] = "OK"
        conn.execute("INSERT INTO events VALUES (2,'attempt',1,'step_finished',?)", (json.dumps(report),))
    assert driver.barrier(tmp_path) is None


def test_barrier_never_chooses_wire_operation_or_new_attempt(tmp_path):
    job = tmp_path / "job"
    job.mkdir()
    with sqlite3.connect(job / "job.sqlite3") as conn:
        conn.execute("CREATE TABLE events(id INTEGER PRIMARY KEY,kind TEXT,number INTEGER,event TEXT,report TEXT)")
        report = {"steps": [{"id": "supervisor_recovery_window", "action": "screenshot", "status": "STARTED"}]}
        conn.execute("INSERT INTO events VALUES (1,'attempt',1,'step_started',?)", (json.dumps(report),))
        report["steps"][-1]["action"] = "wait"
        conn.execute("INSERT INTO events VALUES (2,'attempt',2,'step_started',?)", (json.dumps(report),))
    assert driver.barrier(tmp_path) is None


def test_barrier_missing_journal_is_not_a_kill_point(tmp_path):
    assert driver.barrier(tmp_path) is None
