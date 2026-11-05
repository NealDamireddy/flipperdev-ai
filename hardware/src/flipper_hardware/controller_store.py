"""Atomic controller snapshots and a process lease on a trusted local filesystem."""

import fcntl
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .errors import HarnessError
from .job_store import encode, sync_directory
from .runner import _finite_float, _invalid_constant, _strict_object


def read_bytes(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected regular file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"file exceeds {limit} bytes: {path.name}")
    return data


def decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_strict_object,
                      parse_constant=_invalid_constant, parse_float=_finite_float)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (encode(value) + "\n").encode("utf-8")


class ControllerStore:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()

    @contextmanager
    def lease(self, *, exclusive, initialize=False):
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL if initialize else os.O_RDONLY
        try:
            fd = os.open(self.directory / ".controller.lock", flags | os.O_NOFOLLOW, 0o600)
        except FileNotFoundError as exc:
            raise HarnessError("controller_not_ready", "Controller directory has no lease file") from exc
        try:
            lock = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
            try:
                fcntl.flock(fd, lock | fcntl.LOCK_NB)
            except BlockingIOError:
                if exclusive:
                    raise HarnessError("controller_busy", "Another process owns this controller") from None
                yield False
            else:
                yield True
        finally:
            os.close(fd)

    def read(self):
        path = self.directory / "controller.json"
        if not path.exists():
            raise HarnessError("controller_not_ready", "Controller creation has not published a state")
        state = decode(read_bytes(path, 2 * 1024 * 1024))
        if not isinstance(state, dict) or type(state.get("version")) is not int or state["version"] != 1:
            raise HarnessError("controller_state", "Unsupported controller state version")
        return state

    def write(self, state):
        descriptor, temp = tempfile.mkstemp(prefix=".controller.", dir=self.directory)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(json_bytes(state))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.directory / "controller.json")
            sync_directory(self.directory)
        finally:
            Path(temp).unlink(missing_ok=True)
