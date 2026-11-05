"""Test-only process-kill barriers; run with an installed flipper-hw package.

Never used by production recovery. The parent kills this process only after a
real hardware operation and a fsynced evidence marker. A missed barrier expires.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time


def durable(path, data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['partial_upload', 'case_wait', 'cleanup_uninstall'])
    parser.add_argument('job')
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--port', required=True)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    from flipper_hardware import cli, device, rpc, runner

    def barrier(dev, details):
        artifacts = {}
        for direction, data in dev._wire.items():
            raw = bytes(data)
            path = args.evidence / f'barrier-{direction}.bin'
            durable(path, raw)
            artifacts[path.name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        durable(args.evidence / 'marker.tmp', json.dumps({
            'mode': args.mode, 'pid': os.getpid(), 'time_ns': time.time_ns(),
            'details': details, 'artifacts': artifacts,
        }, indent=2).encode())
        os.replace(args.evidence / 'marker.tmp', args.evidence / 'marker.json')
        fd = os.open(args.evidence, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        time.sleep(30)
        raise RuntimeError('fault barrier expired: parent did not terminate worker')

    if args.mode == 'partial_upload':
        original = rpc.Rpc.upload
        def upload(self, path, data):
            transport = self.transport
            write = transport.write
            def first_write(frame, deadline):
                result = write(frame, deadline)
                barrier(transport, {'path': path, 'artifact_bytes': len(data),
                                    'sent_payload_bytes': min(512, len(data)),
                                    'has_next': len(data) > 512})
                return result
            transport.write = first_write
            try:
                return original(self, path, data)
            finally:
                transport.write = write
        rpc.Rpc.upload = upload
    elif args.mode == 'case_wait':
        original = runner._perform
        def perform(dev, action, values, screenshot, case_dir):
            if action == 'wait' and values['seconds'] == 17:
                barrier(dev.device, {'action': action, 'args': values})
            return original(dev, action, values, screenshot, case_dir)
        runner._perform = perform
    else:
        original = device.Device.uninstall
        def uninstall(self, *values, **kwargs):
            result = original(self, *values, **kwargs)
            barrier(self, {'uninstall_result': result})
            return result
        device.Device.uninstall = uninstall
    return cli.main(['job-run', args.job, '--port', args.port])


if __name__ == '__main__':
    raise SystemExit(main())
