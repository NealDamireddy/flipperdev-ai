"""Bounded wire subset for Official Flipper protobuf 0.25."""

from dataclasses import dataclass
from time import monotonic

from .errors import HarnessError

EMPTY = 4
PING_REQUEST, PING_RESPONSE = 5, 6
STORAGE_LIST_REQUEST, STORAGE_LIST_RESPONSE = 7, 8
STORAGE_READ_REQUEST, STORAGE_READ_RESPONSE = 9, 10
STORAGE_WRITE = 11
STORAGE_DELETE = 12
STORAGE_MKDIR = 13
STORAGE_MD5_REQUEST, STORAGE_MD5_RESPONSE = 14, 15
APP_START = 16
STOP_SESSION = 19
SCREEN_START, SCREEN_STOP, SCREEN_FRAME, GUI_INPUT = 20, 21, 22, 23
STORAGE_STAT_REQUEST, STORAGE_STAT_RESPONSE = 24, 25
VERSION_REQUEST, VERSION_RESPONSE = 39, 40
STORAGE_NOT_EXIST = 7
ASYNC = {SCREEN_FRAME, 58, 70}
MAX_FRAME = 8192
KEYS = {"up": 0, "down": 1, "right": 2, "left": 3, "ok": 4, "back": 5}
EVENTS = {"press": 0, "release": 1, "short": 2, "long": 3}


def varint(value: int) -> bytes:
    result = bytearray()
    while value > 0x7F:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.append(value)
    return bytes(result)


def uint(field: int, value: int) -> bytes:
    return varint(field << 3) + varint(value)


def blob(field: int, value: bytes) -> bytes:
    return varint((field << 3) | 2) + varint(len(value)) + value


def _varint(data, start: int, limit: int = 10):
    value = 0
    for offset in range(limit):
        if start + offset >= len(data):
            return None
        part = data[start + offset]
        value |= (part & 0x7F) << (7 * offset)
        if part < 0x80:
            if value >= 1 << (32 if limit == 5 else 64):
                break
            return value, start + offset + 1
    raise HarnessError("rpc_decode", "Protobuf varint is out of range")


def fields(data: bytes, *, repeated_bytes: int | None = None) -> dict:
    parsed = {}
    pos = 0
    while pos < len(data):
        key = _varint(data, pos, 5)
        if key is None:
            raise HarnessError("rpc_decode", "Truncated protobuf field key")
        number, pos = key
        field, wire = divmod(number, 8)
        if not field or (field in parsed and field != repeated_bytes):
            raise HarnessError("rpc_decode", "Invalid or duplicated protobuf field")
        if field == repeated_bytes and wire != 2:
            raise HarnessError("rpc_decode", "Expected repeated protobuf byte field")
        if wire == 0:
            decoded = _varint(data, pos)
            if decoded is None:
                raise HarnessError("rpc_decode", "Truncated protobuf integer")
            parsed[field], pos = decoded
        elif wire == 2:
            decoded = _varint(data, pos, 5)
            if decoded is None:
                raise HarnessError("rpc_decode", "Truncated protobuf field length")
            length, pos = decoded
            end = pos + length
            if end > len(data):
                raise HarnessError("rpc_decode", "Truncated protobuf byte field")
            if field == repeated_bytes:
                parsed.setdefault(field, []).append(data[pos:end])
            else:
                parsed[field] = data[pos:end]
            pos = end
        else:
            raise HarnessError("rpc_decode", f"Unsupported protobuf wire type {wire}")
    return parsed


def integer(data: dict, field: int) -> int:
    value = data.get(field, 0)
    if not isinstance(value, int) or value > 0xFFFFFFFF:
        raise HarnessError("rpc_decode", "Expected protobuf uint32")
    return value


def bytes_field(data: dict, field: int) -> bytes:
    value = data.get(field)
    if not isinstance(value, bytes):
        raise HarnessError("rpc_decode", "Expected protobuf byte field")
    return value


def encode(command_id: int, tag: int, payload: bytes = b"", *, status: int = 0, has_next: bool = False) -> bytes:
    message = uint(1, command_id) + uint(2, status) + uint(3, int(has_next)) + blob(tag, payload)
    return varint(len(message)) + message


@dataclass(frozen=True)
class Reply:
    command_id: int
    status: int
    has_next: bool
    tag: int
    payload: bytes


def _storage_entry(data: bytes) -> tuple[str, int]:
    kind = integer(data, 1)
    if kind not in (0, 1):
        raise HarnessError("rpc_decode", "Unknown storage entry type")
    return ("file", "directory")[kind], integer(data, 3)


class Rpc:
    def __init__(self, transport, timeout: float, buffer: bytearray | None = None):
        self.transport = transport
        self.timeout = timeout
        self.buffer = bytearray() if buffer is None else buffer
        self._command_id = 0
        self.last_reply = None
        self._abandoned_upload = None
        self.discarded_upload_replies = 0

    def next_id(self) -> int:
        self._command_id = (self._command_id % 0xFFFFFFFF) + 1
        return self._command_id

    def _pop_frame(self) -> Reply | None:
        length = _varint(self.buffer, 0, 5)
        if length is None:
            return None
        size, start = length
        if not 0 < size <= MAX_FRAME:
            raise HarnessError("rpc_frame_size", "RPC frame length is outside bounds", details={"size": size})
        if len(self.buffer) < start + size:
            return None
        raw = bytes(self.buffer[start:start + size])
        del self.buffer[:start + size]
        data = fields(raw)
        command_id, status, more = (integer(data, field) for field in (1, 2, 3))
        content = [field for field in data if field > 3]
        if len(content) != 1 or more not in (0, 1):
            raise HarnessError("rpc_decode", "Malformed RPC envelope")
        tag = content[0]
        return Reply(command_id, status, bool(more), tag, bytes_field(data, tag))

    def receive(self, deadline: float) -> Reply:
        while monotonic() < deadline:
            reply = self._pop_frame()
            if reply is not None:
                if reply.command_id == self._abandoned_upload and reply.tag == EMPTY and not reply.has_next:
                    self.discarded_upload_replies += 1
                    continue
                return reply
            self.buffer.extend(self.transport.read(4096, deadline))
        raise HarnessError("timeout", "Timed out receiving an RPC frame",
                           details={"pending_bytes": len(self.buffer)})

    @staticmethod
    def _check_status(reply: Reply) -> None:
        if reply.status:
            raise HarnessError("rpc_status", f"Device rejected RPC command {reply.command_id}",
                               details={"command_id": reply.command_id, "rpc_status": reply.status})

    def _matching_reply(self, command_id: int, deadline: float) -> Reply:
        while True:
            reply = self.receive(deadline)
            if reply.command_id == 0 and reply.tag in ASYNC and reply.status == 0 and not reply.has_next:
                continue
            if reply.command_id != command_id:
                raise HarnessError("rpc_command_id", "Unexpected RPC command ID",
                                   details={"expected_id": command_id, "received_id": reply.command_id,
                                            "rpc_status": reply.status})
            self.last_reply = reply
            self._check_status(reply)
            return reply

    def response(self, command_id: int, expected: int, deadline: float) -> Reply:
        reply = self._matching_reply(command_id, deadline)
        if reply.tag != expected or reply.has_next:
            raise HarnessError("rpc_response", "Unexpected RPC response",
                               details={"expected_tag": expected, "received_tag": reply.tag,
                                        "has_next": reply.has_next, "command_id": command_id})
        return reply

    def request(self, tag: int, payload: bytes = b"", expected: int = EMPTY, *, deadline=None) -> Reply:
        if deadline is None:
            deadline = monotonic() + self.timeout
        command_id = self.next_id()
        self.transport.write(encode(command_id, tag, payload), deadline)
        return self.response(command_id, expected, deadline)

    def screenshot(self) -> tuple[bytes, int]:
        deadline = monotonic() + self.timeout
        try:
            self.request(SCREEN_START, deadline=deadline)
            while True:
                reply = self.receive(deadline)
                if reply.command_id == 0 and reply.status == 0 and not reply.has_next:
                    if reply.tag in ASYNC - {SCREEN_FRAME}:
                        continue
                    if reply.tag == SCREEN_FRAME:
                        frame = fields(reply.payload)
                        data = bytes_field(frame, 1)
                        orientation = integer(frame, 2)
                        if len(data) == 1024 and orientation in range(4):
                            break
                        raise HarnessError("rpc_screen_frame", "Invalid screen framebuffer",
                                           details={"size": len(data), "orientation": orientation})
                raise HarnessError("rpc_screen_frame", "Unexpected RPC message during screen capture",
                                   details={"command_id": reply.command_id, "tag": reply.tag,
                                            "rpc_status": reply.status})
        except BaseException as exc:
            try:
                self.request(SCREEN_STOP)
            except HarnessError as cleanup:
                if isinstance(exc, HarnessError):
                    exc.details.setdefault("cleanup_errors", []).append(cleanup.as_dict())
            raise
        self.request(SCREEN_STOP)
        return data, orientation

    def input_event(self, key: str, event: str) -> Reply:
        return self.request(GUI_INPUT, uint(1, KEYS[key]) + uint(2, EVENTS[event]))

    def storage_stat(self, path: str) -> tuple[str, int] | None:
        try:
            reply = self.request(STORAGE_STAT_REQUEST, blob(1, path.encode()), STORAGE_STAT_RESPONSE)
        except HarnessError as exc:
            if exc.code == "rpc_status" and exc.details["rpc_status"] == STORAGE_NOT_EXIST:
                return None
            raise
        return _storage_entry(fields(bytes_field(fields(reply.payload), 1)))

    def storage_list(self, path: str, limit: int) -> list[dict]:
        deadline = monotonic() + self.timeout
        command_id = self.next_id()
        self.transport.write(encode(command_id, STORAGE_LIST_REQUEST, blob(1, path.encode())), deadline)
        entries = []
        exceeded = False
        while True:
            reply = self._matching_reply(command_id, deadline)
            if reply.tag != STORAGE_LIST_RESPONSE:
                raise HarnessError("rpc_response", "Unexpected RPC storage list response",
                                   details={"command_id": command_id, "received_tag": reply.tag})
            if not exceeded:
                page = fields(reply.payload, repeated_bytes=1).get(1, [])
                if not page and reply.has_next:
                    raise HarnessError("rpc_decode", "Empty continuation in RPC storage list response")
                exceeded = len(entries) + len(page) > limit
                if not exceeded:
                    for item in page:
                        file = fields(item)
                        kind, size = _storage_entry(file)
                        raw_name = bytes_field(file, 2)
                        try:
                            name = raw_name.decode("utf-8")
                        except UnicodeDecodeError as exc:
                            raise HarnessError("rpc_decode", "Invalid UTF-8 storage entry name") from exc
                        if not 0 < len(raw_name) <= 255 or not name.isprintable() or "/" in name or "\\" in name:
                            raise HarnessError("rpc_decode", "Invalid storage entry name")
                        entries.append({"name": name, "type": kind, "size": size})
            if not reply.has_next:
                if exceeded:
                    raise HarnessError("rpc_storage_size", "Storage list exceeds entry limit",
                                       details={"command_id": command_id, "limit": limit})
                return entries

    def download(self, path: str, limit: int) -> bytes:
        deadline = monotonic() + self.timeout
        command_id = self.next_id()
        self.transport.write(encode(command_id, STORAGE_READ_REQUEST, blob(1, path.encode())), deadline)
        data = bytearray()
        while True:
            reply = self._matching_reply(command_id, deadline)
            if reply.tag != STORAGE_READ_RESPONSE:
                raise HarnessError("rpc_response", "Unexpected RPC storage read response",
                                   details={"command_id": command_id, "received_tag": reply.tag})
            file = bytes_field(fields(reply.payload), 1)
            chunk = bytes_field(fields(file), 4)
            if len(chunk) > 512 or (not chunk and reply.has_next) or len(data) + len(chunk) > limit:
                raise HarnessError("rpc_storage_size", "Remote file exceeds storage read bounds",
                                   details={"command_id": command_id, "limit": limit})
            data.extend(chunk)
            if not reply.has_next:
                return bytes(data)

    def upload(self, path: str, data: bytes) -> Reply:
        deadline = monotonic() + self.timeout
        command_id = self.next_id()
        path_field = blob(1, path.encode())
        read_available = getattr(self.transport, "read_available", None)
        try:
            for offset in range(0, max(1, len(data)), 512):
                more = offset + 512 < len(data)
                payload = path_field + blob(2, blob(4, data[offset:offset + 512]))
                self.transport.write(encode(command_id, STORAGE_WRITE, payload, has_next=more), deadline)
                if more and read_available is not None:
                    self.buffer.extend(read_available(4096))
                    self._check_upload_progress(command_id)
            return self.response(command_id, EMPTY, deadline)
        except BaseException:
            self._abandoned_upload = command_id
            raise

    def _check_upload_progress(self, command_id: int) -> None:
        while (reply := self._pop_frame()) is not None:
            if reply.command_id == self._abandoned_upload and reply.tag == EMPTY and not reply.has_next:
                self.discarded_upload_replies += 1
                continue
            if reply.command_id == 0 and reply.tag in ASYNC and reply.status == 0 and not reply.has_next:
                continue
            if reply.command_id == command_id:
                self._check_status(reply)
            raise HarnessError("rpc_response", "Unexpected response before last upload chunk",
                               details={"command_id": reply.command_id, "tag": reply.tag})
