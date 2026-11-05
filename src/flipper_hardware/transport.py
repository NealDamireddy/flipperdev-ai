"""Flipper USB discovery and a POSIX serial lease with bounded I/O."""

import errno
import hashlib
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
from time import monotonic, sleep

import serial
from serial.tools import list_ports

from .errors import HarnessError


def _port_identity(port) -> str:
    if port.serial_number:
        return f"{port.vid:04x}:{port.pid:04x}:{port.serial_number}"
    if port.location:
        return f"{port.vid:04x}:{port.pid:04x}:usb:{port.location}"
    return _canonical_path(port.device)


def _canonical_path(port: str) -> str:
    resolved = os.path.realpath(port)
    if resolved.startswith("/dev/tty.usbmodem"):
        return resolved.replace("/dev/tty.", "/dev/cu.", 1)
    return resolved


def discover_devices() -> list[dict]:
    devices = {}
    for port in sorted(list_ports.comports(include_links=True), key=lambda p: p.device):
        description = " ".join(filter(None, (port.description, port.product, port.manufacturer)))
        named = "flipper" in (description + " " + port.device).casefold()
        if (port.vid, port.pid) != (0x0483, 0x5740) or not named:
            continue
        identity = _port_identity(port)
        path = _canonical_path(port.device)
        devices.setdefault(identity, {
            "port": path, "serial_number": port.serial_number, "location": port.location,
            "vid": port.vid, "pid": port.pid, "description": description,
            "identity": identity, "aliases": [],
        })
        aliases = devices[identity]["aliases"]
        for candidate in (port.device, path, path.replace("/dev/cu.", "/dev/tty.", 1)):
            if candidate not in aliases and (candidate == port.device or os.path.exists(candidate)):
                aliases.append(candidate)
    return list(devices.values())


def _select_device(port: str | None) -> dict:
    candidates = discover_devices()
    if port is not None:
        candidates = [
            item for item in candidates
            if port in item["aliases"] or _canonical_path(port) == item["port"]
        ]
    if not candidates:
        raise HarnessError("device_not_found", "No matching Flipper USB serial port", details={"port": port})
    if len(candidates) != 1:
        raise HarnessError("multiple_devices", "Select a Flipper serial port", details={"devices": candidates})
    return candidates[0]


def _check_owners(aliases: list[str], *, ignore_pid: int | None = None) -> str:
    lsof = shutil.which("lsof")
    if lsof is None:
        raise HarnessError("owner_unknown", "lsof is required to check existing serial owners")
    try:
        result = subprocess.run(
            [lsof, "-nP", "-Fpc", "--", *aliases], capture_output=True, text=True, timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HarnessError("owner_unknown", "Serial owner probe failed") from exc
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise HarnessError("owner_unknown", "Serial owner probe failed",
                           details={"stderr": result.stderr.strip(), "returncode": result.returncode})
    owners = []
    for line in result.stdout.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            owners.append({"pid": int(line[1:])})
        elif line.startswith("c") and owners:
            owners[-1]["command"] = line[1:]
    if result.stdout.strip() and not owners:
        raise HarnessError("owner_unknown", "Serial owner probe returned unrecognized output")
    owners = [owner for owner in owners if owner["pid"] != ignore_pid]
    if owners:
        raise HarnessError("device_busy", "Flipper serial port already has an owner", details={"owners": owners})
    return "lsof_clear"


class SerialLease:
    """Keep the lock across every CLI/RPC transition in one context."""

    def __init__(self, port: str | None):
        self.requested_port = port
        self.port = None
        self.device = None
        self.owner_check = None
        self.cleanup_errors = []
        self._lock_fd = None
        self._serial = None
        self._exclusive = False

    def __enter__(self):
        import fcntl
        import termios

        self.device = _select_device(self.requested_port)
        self.port = self.device["port"]
        lock_dir = Path(tempfile.gettempdir()) / f"flipper-hardware-{os.getuid()}"
        try:
            lock_dir.mkdir(mode=0o700, exist_ok=True)
            info = lock_dir.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise HarnessError("lease_unsafe", "Unsafe serial lock directory")
            lock_name = hashlib.sha256(self.device["identity"].encode()).hexdigest()
            self._lock_fd = os.open(
                lock_dir / lock_name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600,
            )
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.owner_check = _check_owners(self.device["aliases"])
            self._serial = serial.Serial(baudrate=230400, timeout=0, write_timeout=0.1, exclusive=True)
            self._serial.dtr = False
            self._serial.rts = False
            self._serial.port = self.port
            self._serial.open()
            fcntl.ioctl(self._serial.fileno(), termios.TIOCEXCL)
            self._exclusive = True
            self.owner_check = _check_owners(self.device["aliases"], ignore_pid=os.getpid())
            sleep(0.2)
            self._serial.dtr = True
            return self
        except BaseException as exc:
            self.__exit__(type(exc), exc, exc.__traceback__)
            if isinstance(exc, OSError):
                code = "device_busy" if exc.errno in (errno.EBUSY, errno.EAGAIN, errno.EACCES) else "serial_open"
                raise HarnessError(code, f"Could not claim {self.port}: {exc}",
                                   details={"cleanup_errors": self.cleanup_errors}) from exc
            raise

    def __exit__(self, exc_type, exc, tb):
        import fcntl
        import termios

        if self._serial is not None:
            if self._serial.is_open:
                try:
                    self._serial.dtr = False
                except OSError as error:
                    self.cleanup_errors.append({"code": "dtr_cleanup", "message": str(error)})
                if self._exclusive:
                    try:
                        fcntl.ioctl(self._serial.fileno(), termios.TIOCNXCL)
                    except OSError as error:
                        self.cleanup_errors.append({"code": "serial_exclusive_cleanup", "message": str(error)})
                try:
                    self._serial.close()
                except OSError as error:
                    self.cleanup_errors.append({"code": "serial_close", "message": str(error)})
            self._serial = None
            self._exclusive = False
        if self._lock_fd is not None:
            try:
                os.close(self._lock_fd)
            except OSError as error:
                self.cleanup_errors.append({"code": "lease_close", "message": str(error)})
            self._lock_fd = None
        if self.cleanup_errors:
            if isinstance(exc, HarnessError):
                exc.details.setdefault("cleanup_errors", []).extend(self.cleanup_errors)
            elif exc is None:
                raise HarnessError("cleanup_failed", "Serial lease cleanup failed",
                                   details={"cleanup_errors": self.cleanup_errors})

    def read(self, size: int, deadline: float) -> bytes:
        remaining = deadline - monotonic()
        if remaining <= 0:
            return b""
        try:
            self._serial.timeout = min(0.05, remaining)
            return self._serial.read(min(size, max(1, self._serial.in_waiting)))
        except (OSError, serial.SerialException) as exc:
            raise HarnessError("serial_read", str(exc)) from exc

    def read_available(self, size: int) -> bytes:
        try:
            available = min(size, self._serial.in_waiting)
            if available == 0:
                return b""
            self._serial.timeout = 0
            return self._serial.read(available)
        except OSError as exc:
            raise HarnessError("serial_read", str(exc)) from exc

    def write(self, data: bytes, deadline: float) -> None:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise HarnessError("timeout", "Serial write deadline expired")
        try:
            self._serial.write_timeout = remaining
            if self._serial.write(data) != len(data):
                raise HarnessError("serial_write", "Incomplete serial write")
        except serial.SerialTimeoutException as exc:
            raise HarnessError("timeout", "Serial write deadline expired") from exc
        except (OSError, serial.SerialException) as exc:
            raise HarnessError("serial_write", str(exc)) from exc
