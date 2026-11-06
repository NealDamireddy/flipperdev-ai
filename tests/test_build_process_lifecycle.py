"""Real harmless subprocess checks for build-group ownership under the SDK lock."""
import fcntl
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time

import pytest

from flipperdev.harness import sandbox_tools


@pytest.mark.parametrize('outcome', ['timeout', 'success', 'nonzero', 'interrupt'])
def test_build_descendants_are_stopped_before_lock_release(tmp_path, monkeypatch, outcome):
    workspace = tmp_path / 'app'
    workspace.mkdir()
    state = tmp_path / 'sdk'
    ready = tmp_path / 'child_ready'
    gate = tmp_path / 'gate'
    marker = tmp_path / 'escaped_child'
    script = tmp_path / 'launcher.py'
    child = (
        'import os,time; from pathlib import Path\n'
        f'Path({str(ready)!r}).write_text(str(os.getpid()))\n'
        f'while not Path({str(gate)!r}).exists(): time.sleep(.005)\n'
        f'Path({str(marker)!r}).write_text("survived")\n'
    )
    script.write_text(
        'import subprocess,sys,time; from pathlib import Path\n'
        'print("build stdout",flush=True)\n'
        'print("build stderr",file=sys.stderr,flush=True)\n'
        f'subprocess.Popen([sys.executable,"-c",{child!r}])\n'
        f'while not Path({str(ready)!r}).exists(): time.sleep(.005)\n'
        + ('time.sleep(30)\n' if outcome in ('timeout', 'interrupt') else
           'Path("dist").mkdir()\nPath("dist/test.fap").write_bytes(b"fixture")\n'
           f'sys.exit({7 if outcome == "nonzero" else 0})\n')
    )
    launcher = tmp_path / 'fake-ufbt'
    launcher.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' ' + shlex.quote(str(script)) + '\n')
    launcher.chmod(0o755)
    monkeypatch.setattr(sandbox_tools, 'ufbt_executable', lambda: launcher)
    monkeypatch.setattr(sandbox_tools.shutil, 'which', lambda _: None)

    real_popen = subprocess.Popen
    processes = []

    class ObservedProcess(real_popen):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            processes.append(self)

        def wait(self, timeout=None):
            if outcome == 'interrupt' and timeout is not None:
                deadline = time.monotonic() + 3
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(.01)
                assert ready.exists(), 'Child fixture did not start'
                raise KeyboardInterrupt('fixture cancellation')
            return super().wait(timeout=timeout)

    monkeypatch.setattr(sandbox_tools.subprocess, 'Popen', ObservedProcess)
    real_killpg = os.killpg
    real_flock = fcntl.flock
    events = []

    def kill_while_locked(pgid, sig):
        assert sig == signal.SIGKILL
        with (state / '.ufbt_build.lock').open('a') as competing_lock:
            with pytest.raises(BlockingIOError):
                real_flock(competing_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        events.append('kill_group')
        return real_killpg(pgid, sig)

    def observe_unlock(fd, operation):
        if operation == fcntl.LOCK_UN:
            assert events == ['kill_group']
            assert processes[0].returncode is not None  # Launcher was reaped before unlock.
            events.append('unlock')
        return real_flock(fd, operation)

    monkeypatch.setattr(sandbox_tools.os, 'killpg', kill_while_locked)
    monkeypatch.setattr(sandbox_tools.fcntl, 'flock', observe_unlock)
    log = tmp_path / 'build.log'
    if outcome == 'interrupt':
        with pytest.raises(KeyboardInterrupt, match='fixture cancellation'):
            sandbox_tools.run_isolated_ufbt_build(workspace, state, timeout_sec=1, log_path=log)
    else:
        result = sandbox_tools.run_isolated_ufbt_build(workspace, state, timeout_sec=1, log_path=log)
        assert result['timed_out'] is (outcome == 'timeout')
        assert result['returncode'] == {'timeout': -9, 'success': 0, 'nonzero': 7}[outcome]
        assert result['success'] is (outcome == 'success')
        assert 'build stdout' in log.read_text() and 'build stderr' in log.read_text()
    assert ready.exists()  # Prove there really was a descendant to terminate.
    assert events == ['kill_group', 'unlock']
    gate.touch()
    time.sleep(.15)
    assert not marker.exists(), 'Descendant ran after the build returned/released its lock'
    # Non-child descendants are reaped by the OS; they must no longer be running.
    child_pid = int(ready.read_text())
    with real_popen(['/bin/ps', '-o', 'stat=', '-p', str(child_pid)], stdout=subprocess.PIPE) as ps:
        status = ps.communicate()[0].decode().strip()
    assert not status or status.startswith('Z'), status
    with (state / '.ufbt_build.lock').open('a') as lock:
        real_flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        real_flock(lock.fileno(), fcntl.LOCK_UN)
