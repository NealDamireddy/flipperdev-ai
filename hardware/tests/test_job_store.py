import json
import sqlite3
from contextlib import closing

import pytest

from flipper_hardware.errors import HarnessError
from flipper_hardware.job_store import JobStore


def test_journal_records_immutable_snapshots_and_device_binding(tmp_path):
    store = JobStore(tmp_path)
    manifest = {"version": 1}
    with store.lease(exclusive=True, initialize=True):
        store.initialize(manifest)
        store.reserve("attempt", 1, 1)
        report = {"setup": {}}
        store.checkpoint("attempt", 1, "identity_proven", report, device_uid="first")
        report["setup"]["install_intent"] = {"path": "/app.fap"}
        store.checkpoint("attempt", 1, "install_started", report)
        store.finish("attempt", 1, "INTERRUPTED", report)
        store.reserve("attempt", 2, 2)
        with pytest.raises(HarnessError) as rejected:
            store.checkpoint("attempt", 2, "identity_proven", {}, device_uid="other")
        assert rejected.value.code == "job_device_mismatch"

    frozen, state, operations, uid = store.snapshot()
    assert frozen == manifest
    assert state == "RUNNING"
    assert uid == "first"
    assert [row["event"] for row in operations] == ["attempt_finished", "attempt_reserved"]
    assert [row["mutation_authorized"] for row in operations] == [1, 0]
    with closing(sqlite3.connect(store.database)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        events = conn.execute("SELECT event, report FROM events ORDER BY id").fetchall()
    assert [(event, json.loads(data)) for event, data in events] == [
        ("job_ready", manifest),
        ("attempt_reserved", {}),
        ("identity_proven", {"setup": {}}),
        ("install_started", report),
        ("attempt_finished", report),
        ("attempt_reserved", {}),
    ]
