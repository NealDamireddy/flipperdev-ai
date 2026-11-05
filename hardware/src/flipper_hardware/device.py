"""One leased Flipper Zero with explicit CLI and protobuf session modes."""

from datetime import datetime, timezone
import hashlib
import io
import math
from pathlib import Path
import re
import struct
from time import monotonic, sleep

from PIL import Image

from .errors import HarnessError
from . import rpc
from .transport import SerialLease

PROMPT = b"\r\n>: "
RPC_ECHO = b"start_rpc_session\r\n"
RPC_WAKE_RETRY_SECONDS = 0.1
MAX_CLI_BYTES = 256 * 1024
MAX_FAP_BYTES = 8 * 1024 * 1024
MAX_WIRE_BYTES = 24 * 1024 * 1024
MAX_FIXTURE_BYTES = 64 * 1024
MAX_FIXTURE_ENTRIES = 128
FIRMWARE_COMMIT = "9e810dc399e027e48ce07751df72168abbb19065"
PROTOCOL_PIN = "1c84fa48919cbb71d1cc65236fc0ee36740e24c6"
COMMANDS = {
    "help": "help", "info": "info device", "info device": "info device",
    "device_info": "info device", "free": "free", "free_blocks": "free_blocks",
    "loader info": "loader info", "loader_info": "loader info",
}
LOG_LEVELS = {"default", "error", "warn", "info", "debug", "trace"}
APP_PATH = re.compile(r"/ext/apps/Tools/(?:hw_verify_|hardware_harness/)[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.fap")
FIXTURE_ROOTS = frozenset({"/ext/apps_data/hw_verify_coach_normal", "/ext/apps_data/hw_verify_coach_failure"})
FIXTURE_ROOT = re.compile(r"/ext/apps_data/hw_verify_[A-Za-z0-9_]{1,54}")
FIXTURE_COMPONENT = re.compile(r"[A-Za-z0-9_-](?:[A-Za-z0-9_.-]{0,62}[A-Za-z0-9_-])?")
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
CLI_ERROR = re.compile(
    r"(?im)^(?:\s*(?:error\b|unknown command\b|command\s+[^\r\n]+\s+not found\b|"
    r"not supported\b|usage:|invalid\b))"
)


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _artifact(path: Path, data: bytes) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def _app_path(path: str) -> str:
    if not isinstance(path, str) or not APP_PATH.fullmatch(path):
        raise HarnessError("invalid_remote_path", "Expected a harness-owned .fap path under /ext/apps/Tools")
    return path


def _fixture_path(path: str, roots: frozenset[str]) -> str:
    if isinstance(path, str) and len(path) <= 255:
        parts = path.split("/")
        if "/".join(parts[:4]) in roots and all(
            FIXTURE_COMPONENT.fullmatch(part) for part in parts[4:]
        ):
            return path
    raise HarnessError("invalid_remote_path", "Expected a canonical path in a configured fixture namespace")


def _cli_output(raw: bytes, command: str) -> str:
    output = ANSI.sub("", raw.removesuffix(PROMPT).decode("utf-8", "replace")).replace("\r\n", "\n")
    if output.startswith(command + "\n"):
        output = output[len(command) + 1:]
    return output.strip()


def _loader_state(output: str) -> str | None:
    if output == "No application is running":
        return None
    running = re.fullmatch(r'Application "([^\n]+)" is running', output)
    if running:
        return running[1]
    raise HarnessError("loader_state", "Unrecognized loader status", details={"output": output})


def fap_metadata(data: bytes) -> dict:
    """Read the packed V1 FAP manifest; API minor/major and target follow magic/version."""
    try:
        if not data.startswith(b"\x7fELF\x01\x01\x01") or struct.unpack_from("<H", data, 18)[0] != 40:
            raise ValueError("expected ARM ELF32")
        table_offset = struct.unpack_from("<I", data, 32)[0]
        entry_size, count, names_index = struct.unpack_from("<HHH", data, 46)
        if entry_size != 40 or not 0 < count <= 4096 or names_index >= count:
            raise ValueError("invalid section table")
        names_section = table_offset + names_index * entry_size
        names_offset, names_size = struct.unpack_from("<II", data, names_section + 16)
        if names_offset + names_size > len(data):
            raise ValueError("truncated section names")
        names = data[names_offset:names_offset + names_size]
        for index in range(count):
            name_offset, _, _, _, offset, size = struct.unpack_from("<IIIIII", data, table_offset + index * entry_size)
            if names[name_offset:name_offset + 9] == b".fapmeta\x00":
                if size < 85 or offset + size > len(data):
                    raise ValueError("truncated FAP manifest")
                magic, version = struct.unpack_from("<II", data, offset)
                if (magic, version) != (0x52474448, 1):
                    raise ValueError("unknown FAP manifest format")
                name = data[offset + 20:offset + 52].split(b"\0", 1)[0].decode("utf-8")
                if not name or not name.isprintable():
                    raise ValueError("invalid app name")
                minor, major, target, stack = struct.unpack_from("<HHHH", data, offset + 8)
                return {"application": name, "api_major": major, "api_minor": minor,
                        "hardware_target": target, "stack_size": stack,
                        "app_version": struct.unpack_from("<I", data, offset + 16)[0]}
        raise ValueError("missing FAP manifest")
    except (ValueError, struct.error) as exc:
        raise HarnessError("invalid_fap", f"Invalid FAP: {exc}") from exc


def _fap_name(data: bytes) -> str:
    """Compatibility wrapper retaining the existing structural FAP validation."""
    return fap_metadata(data)["application"]


def _screen_png(data: bytes, orientation: int) -> tuple[bytes, tuple[int, int]]:
    image = Image.new("L", (128, 64), 255)
    pixels = image.load()
    for y in range(64):
        for x in range(128):
            if data[y // 8 * 128 + x] & (1 << (y % 8)):
                pixels[x, y] = 0
    rotation = (None, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_90)
    if rotation[orientation] is not None:
        image = image.transpose(rotation[orientation])
    png = io.BytesIO()
    image.save(png, format="PNG")
    return png.getvalue(), image.size


def require_pinned_profile(identity: dict) -> None:
    commit = identity.get("firmware.commit.hash", "").lower()
    if (
        identity.get("firmware.origin.fork") != "Official"
        or identity.get("firmware.version") != "1.5.1"
        or identity.get("firmware.commit.dirty") != "false"
        or len(commit) < 8 or not FIRMWARE_COMMIT.startswith(commit)
        or tuple(identity.get(f"firmware.api.{key}") for key in ("major", "minor")) != ("88", "2")
        or tuple(identity.get(f"protobuf.version.{key}") for key in ("major", "minor")) != ("0", "25")
    ):
        raise HarnessError("firmware_mismatch", "Write actions require pinned Official 1.5.1 firmware",
                           details={"identity": identity, "expected_commit": FIRMWARE_COMMIT})


class Device:
    def __init__(self, port: str | None, evidence_dir: Path, timeout: float = 5.0, *,
                 fixture_roots: tuple[str, ...] | list[str] | None = None):
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise HarnessError("invalid_timeout", "Device timeout must be greater than 0 and at most 120 seconds")
        if fixture_roots is None:
            self._fixture_roots = FIXTURE_ROOTS
        else:
            if not isinstance(fixture_roots, (tuple, list)):
                raise HarnessError("invalid_fixture_roots", "Expected fixture roots as a tuple or list")
            roots = tuple(fixture_roots)
            if any(not isinstance(root, str) or not FIXTURE_ROOT.fullmatch(root) for root in roots):
                raise HarnessError("invalid_fixture_roots", "Expected canonical /ext/apps_data/hw_verify_ fixture roots")
            self._fixture_roots = frozenset(roots)
        self.port = port
        self.evidence_dir = Path(evidence_dir)
        self.timeout = timeout
        self.cleanup_errors = []
        self.session_events = []
        self._lease = None
        self._mode = "closed"
        self._buffer = bytearray()
        self._rpc = None
        self._rpc_version = None
        self._identity = None
        self._owned_app = None
        self._owned_name = None
        self._installed = {}
        self._sequence = 0
        self._wire = {"rx": bytearray(), "tx": bytearray()}
        self._wire_dropped = {"rx": 0, "tx": 0}

    def _event(self, event: str, **details) -> None:
        self.session_events.append({"event": event, "at": _timestamp(), "monotonic": monotonic(), **details})

    def _save(self, name: str, data: bytes) -> dict:
        self._sequence += 1
        return _artifact(self.evidence_dir / f"{self._sequence:04d}-{name}", data)

    def _record_wire(self, direction: str, data: bytes) -> None:
        channel = self._wire[direction]
        available = MAX_WIRE_BYTES - len(channel)
        channel.extend(data[:available])
        self._wire_dropped[direction] += max(0, len(data) - available)

    def read(self, size: int, deadline: float) -> bytes:
        data = self._lease.read(size, deadline)
        self._record_wire("rx", data)
        return data

    def read_available(self, size: int) -> bytes:
        reader = getattr(self._lease, "read_available", None)
        data = reader(size) if reader else b""
        self._record_wire("rx", data)
        return data

    def write(self, data: bytes, deadline: float) -> None:
        self._lease.write(data, deadline)
        self._record_wire("tx", data)

    def _deadline(self) -> float:
        return monotonic() + self.timeout

    def _until(self, marker: bytes, deadline: float, target: bytearray, *,
               retry_nul_at: float | None = None) -> int:
        nul_wake_retries = 0
        while monotonic() < deadline:
            end = self._buffer.find(marker)
            if end != -1:
                end += len(marker)
                target.extend(self._buffer[:end])
                del self._buffer[:end]
                return nul_wake_retries
            if len(self._buffer) >= MAX_CLI_BYTES:
                break
            if retry_nul_at is not None and monotonic() >= retry_nul_at:
                self.write(b"\x00", deadline)
                nul_wake_retries = 1
                retry_nul_at = None
            read_deadline = deadline if retry_nul_at is None else min(deadline, retry_nul_at)
            self._buffer.extend(self.read(min(4096, MAX_CLI_BYTES - len(self._buffer)), read_deadline))
        target.extend(self._buffer)
        self._buffer.clear()
        if len(target) >= MAX_CLI_BYTES:
            raise HarnessError("cli_output_limit", "CLI response reached byte limit")
        details = {"expected": marker.decode("ascii")}
        if nul_wake_retries:
            details["nul_wake_retries"] = nul_wake_retries
        raise HarnessError("timeout", "Timed out waiting for CLI boundary", details=details)

    def __enter__(self):
        if self._lease is not None or self.session_events:
            raise HarnessError("device_state", "Device context is single-use")
        lease = SerialLease(self.port)
        self._lease = lease.__enter__()
        self.port = self._lease.port
        self._mode = "cli_handshake"
        self._event("claimed", port=self.port, owner_check=getattr(self._lease, "owner_check", None))
        raw = bytearray()
        try:
            self._until(PROMPT, self._deadline(), raw)
            self._mode = "cli"
            self._event("cli_ready", raw=self._save("handshake.bin", raw))
            return self
        except BaseException as exc:
            if isinstance(exc, HarnessError):
                self._failure_artifact(exc, "raw", "handshake-failed.bin", raw)
            self.__exit__(type(exc), exc, exc.__traceback__)
            raise

    def __exit__(self, exc_type, exc, tb):
        if self._lease is None:
            return
        if self._owned_app:
            try:
                self.close_app()
            except Exception as error:
                self._cleanup_error(error)
        if self._mode == "rpc":
            try:
                self._leave_rpc()
            except Exception as error:
                self._cleanup_error(error)
        try:
            self._lease.__exit__(exc_type, exc, tb)
        except Exception as error:
            self._cleanup_error(error)
        for error in getattr(self._lease, "cleanup_errors", []):
            if error not in self.cleanup_errors:
                self.cleanup_errors.append(error)
        self._lease = None
        previous_mode = self._mode
        self._mode = "closed"
        try:
            wire = {
                direction: {**self._save(f"serial-{direction}.bin", data),
                            "dropped_bytes": self._wire_dropped[direction]}
                for direction, data in self._wire.items()
            }
            self._event("released", previous_mode=previous_mode, wire=wire)
        except OSError as error:
            self._cleanup_error(error)
            self._event("released", previous_mode=previous_mode)
        if self.cleanup_errors:
            if isinstance(exc, HarnessError):
                errors = exc.details.setdefault("cleanup_errors", [])
                errors.extend(error for error in self.cleanup_errors if error not in errors)
            elif exc is None:
                raise HarnessError("cleanup_failed", "Device cleanup failed", details={"cleanup_errors": self.cleanup_errors})

    def _failure_artifact(self, error: HarnessError, key: str, name: str, raw: bytes) -> None:
        try:
            error.details[key] = self._save(name, raw)
        except OSError as exc:
            self._cleanup_error(HarnessError("evidence_write", str(exc), details={"artifact": name}))

    def _cleanup_error(self, error: Exception) -> None:
        detail = error.as_dict() if isinstance(error, HarnessError) else {
            "code": "cleanup_failed", "message": str(error),
        }
        self.cleanup_errors.append(detail)
        self._event("cleanup_error", error=detail)

    def _leave_rpc(self) -> None:
        client = self._rpc
        try:
            stopped = client.request(rpc.STOP_SESSION)
            self._mode = "rpc_to_cli"
            deadline = self._deadline()
            # Firmware sends the ACK before setting the CLI pipe's close flag.
            # An early NUL can reach the RPC decoder. Wake the pipe once more
            # if the exact CLI prompt has not arrived.
            self.write(b"\x00", deadline)
            raw = bytearray()
            now = monotonic()
            retry_nul_at = now + min(RPC_WAKE_RETRY_SECONDS, (deadline - now) / 2)
            try:
                nul_wake_retries = self._until(PROMPT, deadline, raw, retry_nul_at=retry_nul_at)
            except HarnessError as exc:
                self._failure_artifact(exc, "raw", "rpc-return-failed.bin", raw or self._buffer)
                raise
            self._mode = "cli"
            self._event("rpc_to_cli", command_id=stopped.command_id, nul_wake_retries=nul_wake_retries,
                        discarded_upload_replies=client.discarded_upload_replies, raw=self._save("rpc-return.bin", raw))
        except BaseException:
            self._mode = "unknown"
            raise
        finally:
            self._rpc = None
            self._rpc_version = None

    def _cli(self) -> None:
        if self._mode == "rpc":
            self._leave_rpc()
        if self._mode != "cli":
            raise HarnessError("device_state", f"CLI is unavailable in mode {self._mode}")

    def _text_command(self, command: str) -> dict:
        self._cli()
        raw = bytearray()
        started = monotonic()
        timestamp = _timestamp()
        try:
            deadline = self._deadline()
            self.write(command.encode("ascii") + b"\r", deadline)
            self._until(PROMPT, deadline, raw)
        except BaseException as exc:
            self._mode = "cli_unconfirmed"
            try:
                self._cancel_cli()
            except HarnessError as cleanup:
                self._cleanup_error(cleanup)
            if isinstance(exc, HarnessError):
                self._failure_artifact(exc, "raw", "cli-failed.bin", raw)
                exc.details["command"] = command
            raise
        artifact = self._save("cli.bin", raw)
        output = _cli_output(bytes(raw), command)
        if not output or CLI_ERROR.search(output):
            raise HarnessError("cli_command", f"CLI command failed: {command}",
                               details={"command": command, "output": output, "raw": artifact})
        return {"status": "ok", "command": command, "output": output, "raw": artifact,
                "started_at": timestamp, "elapsed_seconds": monotonic() - started, "prompt_seen": True}

    def command(self, name: str) -> dict:
        if not isinstance(name, str) or name not in COMMANDS:
            raise HarnessError("invalid_command", "Only allowlisted diagnostic commands are accepted")
        command = COMMANDS[name]
        result = self._text_command(command)
        if command == "info device":
            identity = {
                key.strip(): value.strip()
                for line in result["output"].splitlines()
                if ":" in line
                for key, value in [line.split(":", 1)]
            }
            if not identity.get("hardware.model"):
                raise HarnessError("device_identity", "CLI did not return device identity", details={"raw": result["raw"]})
            self._identity = identity
            result["parsed"] = identity
        elif command == "loader info":
            result["parsed"] = {"application": _loader_state(result["output"])}
        return result

    def probe(self) -> dict:
        results = {name: self.command(name) for name in ("help", "info device", "free", "loader info")}
        return {"status": "ok", "port": self.port, "identity": results["info device"]["parsed"],
                "diagnostics": results, "mode": self._mode}

    def _cancel_cli(self) -> dict:
        deadline = self._deadline()
        self.write(b"\x03", deadline)
        raw = bytearray()
        try:
            self._until(PROMPT, deadline, raw)
        except HarnessError as exc:
            self._failure_artifact(exc, "raw", "cli-cancel-failed.bin", raw)
            raise
        self._mode = "cli"
        return self._save("cli-cancel.bin", raw)

    def capture_logs(self, seconds: float = 2, level: str = "debug") -> dict:
        if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not math.isfinite(seconds) or not 0 < seconds <= 60:
            raise HarnessError("invalid_duration", "Log duration must be greater than 0 and at most 60 seconds")
        if not isinstance(level, str) or level not in LOG_LEVELS:
            raise HarnessError("invalid_log_level", "Unsupported CLI log level")
        self._cli()
        raw = bytearray()
        command = f"log {level}"
        started_at = _timestamp()
        self._mode = "cli_log"
        try:
            self.write(command.encode() + b"\r", self._deadline())
            deadline = monotonic() + seconds
            try:
                self._until(PROMPT, deadline, raw)
            except HarnessError as exc:
                if exc.code != "timeout":
                    raise
            else:
                self._mode = "cli"
                raise HarnessError("cli_log", "Log capture returned to the prompt before cancellation")
        except BaseException as exc:
            if self._mode == "cli_log":
                try:
                    self._cancel_cli()
                except HarnessError as cleanup:
                    self._mode = "cli_unconfirmed"
                    self._cleanup_error(cleanup)
            if isinstance(exc, HarnessError):
                self._failure_artifact(exc, "raw", "logs-failed.bin", raw)
            raise
        try:
            cancellation = self._cancel_cli()
        except HarnessError as exc:
            self._mode = "cli_unconfirmed"
            self._failure_artifact(exc, "capture_raw", "logs-failed.bin", raw)
            self._cleanup_error(exc)
            raise
        output = _cli_output(bytes(raw), command)
        artifact = self._save("logs.bin", raw)
        if not re.search(r"(?m)^Current log level: .+$", output) or "Press CTRL+C to stop..." not in output:
            raise HarnessError("cli_log", "Device did not confirm active logging",
                               details={"raw": artifact, "cancellation": cancellation})
        return {"status": "ok", "command": command, "level": level, "seconds": seconds,
                "started_at": started_at, "ended_at": _timestamp(), "raw": artifact,
                "output": output, "cancellation": cancellation,
                "capture_gap": "Log streaming occupies CLI mode until cancellation."}

    def _check_target(self) -> None:
        if self._identity is None:
            self.command("info device")
        require_pinned_profile(self._identity)

    def _enter_rpc(self) -> rpc.Rpc:
        if self._mode == "rpc":
            if self._rpc_version == (0, 25):
                return self._rpc
            raise HarnessError("rpc_version", "RPC version has not been verified")
        self._cli()
        deadline = self._deadline()
        self._mode = "cli_to_rpc"
        raw = bytearray()
        try:
            self.write(RPC_ECHO[:-1], deadline)
            self._until(RPC_ECHO, deadline, raw)
            self._rpc = rpc.Rpc(self, self.timeout, self._buffer)
            self._mode = "rpc"
            token = b"flipper-hardware"
            ping = self._rpc.request(rpc.PING_REQUEST, rpc.blob(1, token), rpc.PING_RESPONSE, deadline=deadline)
            if rpc.bytes_field(rpc.fields(ping.payload), 1) != token:
                raise HarnessError("rpc_handshake", "RPC ping did not echo handshake token")
            version_reply = self._rpc.request(rpc.VERSION_REQUEST, expected=rpc.VERSION_RESPONSE, deadline=deadline)
            version = rpc.fields(version_reply.payload)
            self._rpc_version = (rpc.integer(version, 1), rpc.integer(version, 2))
            if self._rpc_version != (0, 25):
                raise HarnessError("rpc_version", "RPC protocol is outside pinned version",
                                   details={"observed": self._rpc_version, "expected": (0, 25)})
        except BaseException:
            if self._mode != "rpc" or self._rpc_version is None:
                self._mode = "unknown"
            raise
        self._event("cli_to_rpc", protocol=list(self._rpc_version), protocol_pin=PROTOCOL_PIN,
                    ping_command_id=ping.command_id, version_command_id=version_reply.command_id,
                    raw=self._save("rpc-echo.bin", raw), capture_gap="CLI logs unavailable in RPC mode.")
        return self._rpc

    def screenshot(self, path: Path) -> dict:
        client = self._enter_rpc()
        data, orientation = client.screenshot()
        raw = self._save("framebuffer.bin", data)
        png, (width, height) = _screen_png(data, orientation)
        return {"status": "ok", **_artifact(Path(path), png), "width": width, "height": height,
                "orientation": orientation, "raw": raw, "at": _timestamp(),
                "command_id": client.last_reply.command_id, "rpc_status": client.last_reply.status}

    def press(self, key: str, kind: str = "short") -> dict:
        if not isinstance(key, str) or key not in rpc.KEYS or kind not in ("short", "long"):
            raise HarnessError("invalid_input", "Expected a Flipper key and short or long gesture")
        self._check_target()
        client = self._enter_rpc()
        replies = []
        try:
            for event in ("press", kind, "release"):
                reply = client.input_event(key, event)
                replies.append({"event": event, "command_id": reply.command_id, "rpc_status": reply.status})
        except BaseException as exc:
            try:
                client.input_event(key, "release")
            except HarnessError as cleanup:
                self._cleanup_error(cleanup)
                if isinstance(exc, HarnessError):
                    exc.details.setdefault("cleanup_errors", []).append(cleanup.as_dict())
            raise
        return {"status": "ok", "key": key, "kind": kind, "events": replies, "at": _timestamp()}

    def list_fixture(self, remote_path: str) -> dict:
        """Return directory metadata as reported by firmware at enumeration time."""
        path = _fixture_path(remote_path, self._fixture_roots)
        client = self._enter_rpc()
        entries = client.storage_list(path, MAX_FIXTURE_ENTRIES)
        return {"status": "ok", "remote_path": path, "entries": entries, "at": _timestamp(),
                "command_id": client.last_reply.command_id, "rpc_status": client.last_reply.status}

    def _read_fixture(self, client: rpc.Rpc, path: str) -> dict:
        entry = client.storage_stat(path)
        if entry is None:
            raise HarnessError("rpc_status", "Fixture path does not exist",
                               details={"remote_path": path, "command_id": client.last_reply.command_id,
                                        "rpc_status": rpc.STORAGE_NOT_EXIST})
        kind, size = entry
        if kind != "file":
            raise HarnessError("fixture_not_file", "Fixture path is not a regular file",
                               details={"remote_path": path})
        if size > MAX_FIXTURE_BYTES:
            raise HarnessError("rpc_storage_size", "Fixture file exceeds read bounds",
                               details={"remote_path": path, "size": size, "limit": MAX_FIXTURE_BYTES})
        data = client.download(path, MAX_FIXTURE_BYTES)
        raw = self._save("fixture.bin", data)
        if len(data) != size:
            raise HarnessError("fixture_changed", "Fixture size changed between stat and read",
                               details={"remote_path": path, "expected_bytes": size, "raw": raw})
        return {"status": "ok", "remote_path": path, "bytes": raw["bytes"], "sha256": raw["sha256"],
                "raw": raw, "at": _timestamp(), "command_id": client.last_reply.command_id,
                "rpc_status": client.last_reply.status}

    def read_fixture(self, remote_path: str) -> dict:
        path = _fixture_path(remote_path, self._fixture_roots)
        return self._read_fixture(self._enter_rpc(), path)

    def write_new_fixture(self, remote_path: str, data: bytes) -> dict:
        """Create a fixture with no concurrent device-side writer in the namespace."""
        path = _fixture_path(remote_path, self._fixture_roots)
        if not isinstance(data, bytes) or len(data) > MAX_FIXTURE_BYTES:
            raise HarnessError("invalid_fixture_data", "Expected bounded fixture bytes")
        self._check_target()
        client = self._enter_rpc()
        # Firmware implements upload with CREATE_ALWAYS, so require absence under the lease first.
        if client.storage_stat(path) is not None:
            raise HarnessError("fixture_exists", "Fixture path already exists", details={"remote_path": path})
        try:
            reply = client.upload(path, data)
            observed = self._read_fixture(client, path)
        except HarnessError as exc:
            exc.details.update(remote_path=path, remote_state="unverified_after_write_failure")
            raise
        expected = hashlib.sha256(data).hexdigest()
        if observed["sha256"] != expected:
            raise HarnessError("fixture_hash_mismatch", "Written fixture differs from expected bytes",
                               details={"expected_sha256": expected, "observed": observed})
        return {**observed, "verified": True, "write_command_id": reply.command_id}

    def remove_fixture_file(self, remote_path: str, expected_sha256: str) -> dict:
        """Delete a matching fixture file with no concurrent device-side writer."""
        path = _fixture_path(remote_path, self._fixture_roots)
        if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9A-Fa-f]{64}", expected_sha256):
            raise HarnessError("invalid_fixture_digest", "Expected a SHA-256 hex digest")
        self._check_target()
        client = self._enter_rpc()
        observed = self._read_fixture(client, path)
        if observed["sha256"] != expected_sha256.lower():
            raise HarnessError("fixture_hash_mismatch", "Fixture does not match expected SHA-256",
                               details={"expected_sha256": expected_sha256.lower(), "observed": observed})
        reply = client.request(rpc.STORAGE_DELETE, rpc.blob(1, path.encode()) + rpc.uint(2, 0))
        if client.storage_stat(path) is not None:
            raise HarnessError("fixture_remove_unverified", "Fixture path remains after deletion",
                               details={"remote_path": path, "command_id": reply.command_id})
        return {"status": "ok", "remote_path": path, "removed": True, "verified": True,
                "observed_before": observed, "command_id": reply.command_id, "rpc_status": reply.status,
                "at": _timestamp()}

    def remove_fixture_directory(self, remote_path: str) -> dict:
        """Remove an empty fixture directory with no concurrent device-side writer."""
        path = _fixture_path(remote_path, self._fixture_roots)
        self._check_target()
        client = self._enter_rpc()
        entry = client.storage_stat(path)
        reply = client.last_reply
        removed = entry is not None
        if removed:
            if entry[0] != "directory":
                raise HarnessError("fixture_not_directory", "Fixture path is not a directory",
                                   details={"remote_path": path})
            if client.storage_list(path, MAX_FIXTURE_ENTRIES):
                raise HarnessError("fixture_directory_not_empty", "Fixture directory contains entries",
                                   details={"remote_path": path})
            reply = client.request(rpc.STORAGE_DELETE, rpc.blob(1, path.encode()) + rpc.uint(2, 0))
            if client.storage_stat(path) is not None:
                raise HarnessError("fixture_remove_unverified", "Fixture path remains after deletion",
                                   details={"remote_path": path, "command_id": reply.command_id})
        return {"status": "ok", "remote_path": path, "removed": removed, "verified_absent": True,
                "command_id": reply.command_id, "rpc_status": reply.status, "at": _timestamp()}

    def install(self, local_path: Path, remote_path: str) -> dict:
        path = _app_path(remote_path)
        source = Path(local_path)
        try:
            with source.open("rb") as stream:
                data = stream.read(MAX_FAP_BYTES + 1)
        except OSError as exc:
            raise HarnessError("local_file", f"Could not read FAP: {exc}") from exc
        if source.suffix != ".fap" or len(data) > MAX_FAP_BYTES:
            raise HarnessError("invalid_fap", "Expected a bounded .fap ELF file")
        application = _fap_name(data)
        self._check_target()
        client = self._enter_rpc()
        self._installed.pop(path, None)
        parents = ["/ext/apps", "/ext/apps/Tools"]
        if path.startswith("/ext/apps/Tools/hardware_harness/"):
            parents.append("/ext/apps/Tools/hardware_harness")
        for parent in parents:
            try:
                client.request(rpc.STORAGE_MKDIR, rpc.blob(1, parent.encode()))
            except HarnessError as exc:
                if exc.code != "rpc_status" or exc.details["rpc_status"] != 6:
                    raise
        try:
            reply = client.upload(path, data)
        except HarnessError as exc:
            exc.details.update(remote_path=path, remote_state="unverified_after_write_failure")
            raise
        md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
        verified = self._remote_md5(client, path)
        if verified != md5:
            raise HarnessError("install_hash_mismatch", "Remote FAP checksum differs",
                               details={"expected_md5": md5, "remote_md5": verified, "remote_path": path})
        result = {"status": "ok", "local_path": str(source), "remote_path": path, "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest(), "remote_md5": verified, "verified": True,
                  "application": application,
                  "command_id": reply.command_id, "rpc_status": reply.status, "at": _timestamp()}
        self._installed[path] = result
        return result

    def uninstall(self, remote_path: str, expected_sha256: str) -> dict:
        """Remove a hash-matched harness FAP while the loader is idle.

        Caller must exclude device-side filesystem writers; RPC has no conditional delete.
        Application data is retained.
        """
        path = _app_path(remote_path)
        if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9A-Fa-f]{64}", expected_sha256):
            raise HarnessError("invalid_fap_digest", "Expected a SHA-256 hex digest")
        self._check_target()
        loader = self.command("loader info")
        if loader["parsed"]["application"] is not None:
            raise HarnessError("app_busy", "Uninstall requires an idle loader")
        client = self._enter_rpc()
        entry = client.storage_stat(path)
        if entry is None:
            return {"status": "ok", "remote_path": path, "removed": False,
                    "verified_absent": True, "at": _timestamp()}
        kind, size = entry
        if kind != "file" or not 0 < size <= MAX_FAP_BYTES:
            raise HarnessError("invalid_fap", "Uninstall target is not a bounded regular FAP")
        data = client.download(path, MAX_FAP_BYTES)
        observed = self._save("uninstall-fap.bin", data)
        if len(data) != size or observed["sha256"] != expected_sha256.lower():
            raise HarnessError("uninstall_hash_mismatch", "Remote FAP differs from cleanup manifest",
                               details={"expected_sha256": expected_sha256, "observed": observed})
        reply = client.request(rpc.STORAGE_DELETE, rpc.blob(1, path.encode()) + rpc.uint(2, 0))
        if client.storage_stat(path) is not None:
            raise HarnessError("uninstall_unverified", "FAP remains after deletion")
        self._installed.pop(path, None)
        return {"status": "ok", "remote_path": path, "removed": True,
                "verified_absent": True, "observed_before": observed,
                "command_id": reply.command_id, "rpc_status": reply.status, "at": _timestamp()}

    def _remote_md5(self, client: rpc.Rpc, path: str) -> str:
        response = client.request(rpc.STORAGE_MD5_REQUEST, rpc.blob(1, path.encode()), rpc.STORAGE_MD5_RESPONSE)
        digest = rpc.bytes_field(rpc.fields(response.payload), 1)
        if not re.fullmatch(b"[0-9A-Fa-f]{32}", digest):
            raise HarnessError("rpc_md5", "Device returned malformed MD5")
        return digest.decode("ascii").lower()

    def launch(self, remote_path: str) -> dict:
        path = _app_path(remote_path)
        self._check_target()
        before = self.command("loader info")
        app = before["parsed"]["application"]
        if app is not None:
            raise HarnessError("app_busy", "Device loader is already occupied", details={"application": app})
        self._owned_app = self._owned_name = None
        client = self._enter_rpc()
        installed = self._installed.get(path)
        remote_md5 = self._remote_md5(client, path)
        if installed:
            expected_name = installed["application"]
            if remote_md5 != installed["remote_md5"]:
                raise HarnessError("install_hash_mismatch", "Remote FAP changed before launch",
                                   details={"remote_path": path, "remote_md5": remote_md5})
        else:
            data = client.download(path, MAX_FAP_BYTES)
            if hashlib.md5(data, usedforsecurity=False).hexdigest() != remote_md5:
                raise HarnessError("install_hash_mismatch", "Remote FAP changed before launch",
                                   details={"remote_path": path, "remote_md5": remote_md5})
            expected_name = _fap_name(data)
        reply = client.request(rpc.APP_START, rpc.blob(1, path.encode()))
        self._owned_app = path
        self._owned_name = expected_name
        after = self.command("loader info")
        observed_name = after["parsed"]["application"]
        if observed_name != expected_name:
            self._owned_app = self._owned_name = None
            raise HarnessError("app_ownership" if observed_name else "app_not_running",
                               "Loader did not report the requested FAP name after launch",
                               details={"expected": expected_name, "loader": after})
        return {"status": "ok", "remote_path": path, "application": self._owned_name,
                "remote_md5": remote_md5, "installed_this_session": installed is not None,
                "command_id": reply.command_id, "rpc_status": reply.status,
                "loader_before": before, "loader_after": after, "at": _timestamp()}

    def close_app(self) -> dict:
        if self._owned_app is None:
            return {"status": "ok", "closed": False, "reason": "no_owned_app"}
        before = self.command("loader info")
        app = before["parsed"]["application"]
        if app is None:
            self._owned_app = self._owned_name = None
            return {"status": "ok", "closed": False, "reason": "already_closed", "loader": before}
        if app != self._owned_name:
            raise HarnessError("app_ownership", "Current loader app does not match the harness launch",
                               details={"observed": app, "expected": self._owned_name, "loader": before})
        close_request = self._text_command("loader close")
        if "has to be closed manually" in close_request["output"]:
            self.press("back")
        deadline = self._deadline()
        while True:
            after = self.command("loader info")
            current = after["parsed"]["application"]
            if current is None:
                self._owned_app = self._owned_name = None
                return {"status": "ok", "closed": True, "loader": after, "close_request": close_request}
            if current != app or monotonic() >= deadline:
                raise HarnessError("app_close_failed", "Owned app did not return the loader to idle",
                                   details={"loader": after, "close_request": close_request})
            sleep(0.05)
