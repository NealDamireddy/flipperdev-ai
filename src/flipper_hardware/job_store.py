"""Local SQLite journal and process lease for durable verification jobs."""

import fcntl
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .errors import HarnessError
from .runner import stamp


DATABASE = "job.sqlite3"
LOCK = ".job.lock"
SCHEMA = """
CREATE TABLE job (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    manifest TEXT NOT NULL,
    state TEXT NOT NULL,
    device_uid TEXT
);
CREATE TABLE operations (
    kind TEXT NOT NULL CHECK (kind IN ('attempt', 'recovery')),
    number INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    state TEXT NOT NULL,
    started TEXT NOT NULL,
    finished TEXT,
    PRIMARY KEY (kind, number)
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    kind TEXT,
    number INTEGER,
    event TEXT NOT NULL,
    recorded TEXT NOT NULL,
    report TEXT NOT NULL,
    FOREIGN KEY (kind, number) REFERENCES operations(kind, number)
);
CREATE INDEX operation_events ON events (kind, number, id);
"""


def encode(data):
    return json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def durable_file(path, data, *, readonly=False):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        if readonly:
            os.fchmod(stream.fileno(), 0o444)
        os.fsync(stream.fileno())


class JobStore:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.database = self.directory / DATABASE

    def _open(self, mode):
        conn = sqlite3.connect(f"{self.database.as_uri()}?mode={mode}", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            if mode != "ro":
                conn.execute("PRAGMA synchronous = FULL")
        except BaseException:
            conn.close()
            raise
        return conn

    @contextmanager
    def lease(self, *, exclusive, initialize=False):
        """A stable flock inode is retained for the full lifetime of the job."""
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL if initialize else os.O_RDONLY
        try:
            fd = os.open(self.directory / LOCK, flags | os.O_NOFOLLOW, 0o600)
        except FileNotFoundError as exc:
            raise HarnessError("job_not_ready", "Job directory has no lease file") from exc
        try:
            try:
                lock = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
                fcntl.flock(fd, lock | fcntl.LOCK_NB)
            except BlockingIOError:
                if exclusive:
                    raise HarnessError("job_busy", "Another process owns this job") from None
                yield False
            else:
                yield True
        finally:
            os.close(fd)

    def initialize(self, manifest):
        with closing(self._open("rwc")) as conn:
            if conn.execute("PRAGMA journal_mode = WAL").fetchone()[0] != "wal":
                raise HarnessError("job_store", "SQLite WAL mode is required")
            conn.executescript(SCHEMA)
            with conn:
                conn.execute("INSERT INTO job VALUES (1, ?, 'READY', NULL)", (encode(manifest),))
                self._event(conn, None, None, "job_ready", manifest)
        sync_directory(self.directory)

    @staticmethod
    def _event(conn, kind, number, event, report):
        conn.execute("INSERT INTO events(kind, number, event, recorded, report) VALUES (?, ?, ?, ?, ?)",
                     (kind, number, event, encode(stamp()), encode(report)))

    def snapshot(self):
        if not self.database.is_file():
            raise HarnessError("job_not_ready", "Job creation has not produced a durable journal")
        with closing(self._open("ro")) as conn:
            conn.execute("BEGIN")
            try:
                job = conn.execute("SELECT manifest, state, device_uid FROM job").fetchone()
            except sqlite3.OperationalError as exc:
                if "no such table: job" not in str(exc):
                    raise
                job = None
            if job is None:
                raise HarnessError("job_not_ready", "Job creation has not finished")
            rows = conn.execute("""
                SELECT operations.*, events.event, events.report,
                       EXISTS (
                           SELECT 1 FROM events WHERE kind = operations.kind
                               AND number = operations.number AND event = 'install_started'
                       ) AS mutation_authorized,
                       (
                           SELECT count(*) FROM events WHERE kind = operations.kind
                               AND number = operations.number AND event = 'cleanup_back_started'
                       ) AS back_intents
                FROM operations
                JOIN events ON events.id = (
                    SELECT max(id) FROM events WHERE kind = operations.kind AND number = operations.number
                ) ORDER BY operations.number
            """).fetchall()
        operations = []
        for row in rows:
            operation = dict(row)
            for key in ("started", "finished", "report"):
                if operation[key] is not None:
                    operation[key] = json.loads(operation[key])
            operations.append(operation)
        return json.loads(job["manifest"]), job["state"], operations, job["device_uid"]

    def reserve(self, kind, number, attempt):
        state = {"attempt": "RUNNING", "recovery": "RECOVERING"}[kind]
        with closing(self._open("rw")) as conn, conn:
            conn.execute("INSERT INTO operations VALUES (?, ?, ?, ?, ?, NULL)",
                         (kind, number, attempt, state, encode(stamp())))
            self._event(conn, kind, number, f"{kind}_reserved", {})
            conn.execute("UPDATE job SET state = ?", (state,))

    def checkpoint(self, kind, number, event, report, *, device_uid=None):
        with closing(self._open("rw")) as conn, conn:
            if device_uid is not None:
                conn.execute("UPDATE job SET device_uid = ? WHERE device_uid IS NULL", (device_uid,))
                expected = conn.execute("SELECT device_uid FROM job").fetchone()[0]
                if device_uid != expected:
                    raise HarnessError("job_device_mismatch", "Device differs from the job's hardware.uid",
                                       details={"expected_uid": expected, "observed_uid": device_uid})
            self._event(conn, kind, number, event, report)

    def finish(self, kind, number, state, report, *, event=None, operation_state=None):
        with closing(self._open("rw")) as conn, conn:
            self._event(conn, kind, number, event or f"{kind}_finished", report)
            conn.execute("UPDATE operations SET state = ?, finished = ? WHERE kind = ? AND number = ?",
                         (operation_state or state, encode(stamp()), kind, number))
            conn.execute("UPDATE job SET state = ?", (state,))
