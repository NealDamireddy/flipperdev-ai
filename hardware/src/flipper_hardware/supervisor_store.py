"""Atomic supervisor snapshots with one local process owner."""

import fcntl
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .controller_store import decode, json_bytes, read_bytes
from .errors import HarnessError
from .job_store import sync_directory


class SupervisorStore:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()

    @contextmanager
    def lease(self, *, exclusive, initialize=False):
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL if initialize else os.O_RDONLY
        try:
            fd = os.open(self.directory / '.supervisor.lock', flags | os.O_NOFOLLOW, 0o600)
        except FileNotFoundError as exc:
            raise HarnessError('supervisor_not_ready', 'Supervisor directory has no lease file') from exc
        try:
            try:
                fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            except BlockingIOError:
                if exclusive:
                    raise HarnessError('supervisor_busy', 'Another process owns this supervisor') from None
                yield False
            else:
                yield True
        finally:
            os.close(fd)

    def read(self):
        path = self.directory / 'supervisor.json'
        if not path.exists():
            raise HarnessError('supervisor_not_ready', 'Supervisor creation has not published a state')
        state = decode(read_bytes(path, 2 * 1024 * 1024))
        if not isinstance(state, dict) or type(state.get('version')) is not int or state['version'] != 1:
            raise HarnessError('supervisor_state', 'Unsupported supervisor state version')
        return state

    def write(self, state):
        descriptor, temp = tempfile.mkstemp(prefix='.supervisor.', dir=self.directory)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(json_bytes(state))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.directory / 'supervisor.json')
            sync_directory(self.directory)
        finally:
            Path(temp).unlink(missing_ok=True)
