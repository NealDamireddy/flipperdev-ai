from collections import deque
from time import monotonic, sleep

import pytest

from flipper_hardware import HarnessError, rpc


class Wire:
    def __init__(self, *chunks):
        self.chunks = deque(chunks)
        self.writes = []

    def read(self, size, deadline):
        if self.chunks:
            return self.chunks.popleft()
        sleep(max(0, deadline - monotonic()))
        return b""

    def write(self, data, deadline):
        self.writes.append(data)


def decode_write(frame):
    _, start = rpc._varint(frame, 0, 5)
    return rpc.fields(frame[start:])


def test_screen_waits_for_start_ack_and_handles_split_and_coalesced_frames():
    fresh = bytes([0x40]) * 1024
    stale = rpc.encode(0, rpc.SCREEN_FRAME, rpc.blob(1, bytes(1024)))
    frame = rpc.encode(0, rpc.SCREEN_FRAME, rpc.blob(1, fresh) + rpc.uint(2, 2))
    transport = Wire(stale[:1], stale[1:] + rpc.encode(1, rpc.EMPTY) + frame[:11],
                     frame[11:] + rpc.encode(2, rpc.EMPTY))

    assert rpc.Rpc(transport, 0.2).screenshot() == (fresh, 2)
    assert [list(decode_write(data))[-1] for data in transport.writes] == [rpc.SCREEN_START, rpc.SCREEN_STOP]


@pytest.mark.parametrize(
    ("incoming", "code"),
    [
        (rpc.encode(2, rpc.EMPTY), "rpc_command_id"),
        (rpc.encode(1, rpc.EMPTY, status=7), "rpc_status"),
        (rpc.encode(1, rpc.EMPTY, has_next=True), "rpc_response"),
        (b"\x80" * 5, "rpc_decode"),
        (rpc.varint(rpc.MAX_FRAME + 1), "rpc_frame_size"),
    ],
)
def test_invalid_response_cannot_satisfy_request(incoming, code):
    with pytest.raises(HarnessError) as error:
        rpc.Rpc(Wire(incoming), 0.05).request(rpc.SCREEN_STOP)
    assert error.value.code == code


def test_screenshot_timeout_attempts_stop_and_preserves_primary_failure():
    transport = Wire(rpc.encode(1, rpc.EMPTY))
    with pytest.raises(HarnessError) as error:
        rpc.Rpc(transport, 0.01).screenshot()
    assert error.value.code == "timeout"
    assert len(transport.writes) == 2
    assert error.value.details["cleanup_errors"][0]["code"] == "timeout"


def test_upload_chunks_binary_data_with_single_command_id():
    transport = Wire(rpc.encode(1, rpc.EMPTY))
    data = bytes(range(256)) * 5 + b"\x00\xff"
    path = "/ext/apps/Tools/hw_verify_counter.fap"
    reply = rpc.Rpc(transport, 0.1).upload(path, data)
    messages = list(map(decode_write, transport.writes))
    assert reply.command_id == 1
    assert [item[1] for item in messages] == [1, 1, 1]
    assert [item[3] for item in messages] == [1, 1, 0]
    payloads = [rpc.fields(item[rpc.STORAGE_WRITE]) for item in messages]
    assert all(item[1] == path.encode() for item in payloads)
    chunks = [rpc.fields(item[2])[4] for item in payloads]
    assert [len(chunk) for chunk in chunks] == [512, 512, 258]
    assert b"".join(chunks) == data


def test_upload_error_aborts_remaining_chunks_and_drains_duplicate_status_for_stop():
    class EarlyErrorWire(Wire):
        def read_available(self, size):
            return self.chunks.popleft()

    failed = rpc.encode(1, rpc.EMPTY, status=7)
    transport = EarlyErrorWire(failed, failed + rpc.encode(2, rpc.EMPTY))
    client = rpc.Rpc(transport, 0.1)
    with pytest.raises(HarnessError) as error:
        client.upload("/ext/apps/Tools/hw_verify_counter.fap", bytes(1536))
    assert error.value.code == "rpc_status"
    assert error.value.details["rpc_status"] == 7
    assert len(transport.writes) == 1
    assert client.request(rpc.STOP_SESSION).command_id == 2
    assert client.discarded_upload_replies == 1
