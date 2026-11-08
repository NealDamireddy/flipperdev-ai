"""Build targets are independent of the Momentum retrieval corpus pin."""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path
import struct
from zipfile import ZipFile
from flipperdev.config import load_firmware_pin
from flipperdev.verification.ufbt_env import DEFAULT_UFBT_STATE_DIR

DEFAULT_PROFILE = 'momentum'
OFFICIAL_PROFILE = 'official-1.5.1'
OFFICIAL_SHA256 = 'dfde39df32ba8a9789b26afc1d702579ad8399a1c285770637cfe3287b2e2ffe'
OFFICIAL_COMMIT = '9e810dc399e027e48ce07751df72168abbb19065'

def profile_spec(profile=DEFAULT_PROFILE):
    pin = load_firmware_pin().momentum
    if profile == DEFAULT_PROFILE:
        return {'build_profile': profile, 'firmware_commit': pin.git_commit,
                'sdk_artifact_sha256': pin.sdk.sha256, 'api_version': pin.api_version, 'hw_target': 'f7'}
    if profile == OFFICIAL_PROFILE:
        return {'build_profile': profile, 'firmware_commit': OFFICIAL_COMMIT,
                'sdk_artifact_sha256': OFFICIAL_SHA256, 'api_version': '88.2', 'hw_target': 'f7'}
    raise ValueError('Unknown build target')

def configured_target(profile=DEFAULT_PROFILE):
    spec = profile_spec(profile)
    if profile == DEFAULT_PROFILE:
        path = DEFAULT_UFBT_STATE_DIR
    else:
        value = os.environ.get('FLIPPER_OFFICIAL_UFBT_STATE_DIR')
        if not value or not Path(value).is_absolute():
            raise ValueError('Official target requires an absolute FLIPPER_OFFICIAL_UFBT_STATE_DIR')
        path = Path(value)
    if path.is_symlink() or not path.is_dir():
        raise ValueError('Build SDK directory must be an existing non-symlink directory')
    return {**spec, 'sdk_state_dir': str(path.resolve())}

def validate_official_sdk(state_dir, state):
    """Bind deployed compiler inputs to the trusted archive, not editable metadata."""
    archive = Path(state.get('file_path', ''))
    if not archive.is_absolute() or archive.is_symlink() or not archive.is_file():
        raise ValueError('Official SDK requires its original regular pinned archive')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != OFFICIAL_SHA256:
        raise ValueError('Official SDK archive hash mismatch')
    root = state_dir / 'current'
    prefixes = ('sdk_headers/', 'scripts/', 'lib/')
    with ZipFile(archive) as sdk:
        expected = {n for n in sdk.namelist() if n.startswith(prefixes) and not n.endswith('/')}
        observed = set()
        for folder in ('sdk_headers', 'scripts', 'lib'):
            for path in (root / folder).rglob('*'):
                if path.is_symlink():
                    raise ValueError('Official SDK deployment contains a symlink')
                if path.is_file():
                    observed.add(path.relative_to(root).as_posix())
        # Cache files are not trusted. Official builds run only a fresh archive
        # deployment (prepare_official_build_state), never this scripts tree.
        observed = {n for n in observed if '__pycache__' not in Path(n).parts and not n.endswith('.pyc')}
        if observed != expected or any((root / n).read_bytes() != sdk.read(n) for n in expected):
            raise ValueError('Official SDK deployment differs from pinned archive')
    if state.get('hw_target') != 'f7':
        raise ValueError('Official SDK target mismatch')
    return {**state, 'git_commit': OFFICIAL_COMMIT, 'sdk_sha256': OFFICIAL_SHA256}

def prepare_official_build_state(state_dir, destination):
    """Create private SDK code from authenticated bytes, never existing Python caches.

    Neither launcher nor SCons child imports reference the user's SDK scripts.
    The only shared directory is the already validated compiler toolchain.
    """
    state = json.loads((state_dir / 'current/ufbt_state.json').read_text())
    raw = Path(state['file_path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != OFFICIAL_SHA256:
        raise ValueError('Official SDK archive hash mismatch')
    current = destination / 'current'
    current.mkdir(parents=True)
    with ZipFile(io.BytesIO(raw)) as archive:
        for item in archive.infolist():
            path = Path(item.filename)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Unsafe SDK archive path')
            if '__pycache__' in path.parts or path.suffix in ('.pyc', '.pyo'):
                continue
            target = current / path
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(item))
                target.chmod((item.external_attr >> 16) & 0o777 or 0o644)
    (current / 'ufbt_state.json').write_text(json.dumps(state))
    (destination / 'toolchain').symlink_to((state_dir / 'toolchain').resolve(), target_is_directory=True)
    return destination

def artifact_profile(data):
    """Read target/API from the FAP's ELF metadata without executing it."""
    try:
        if not data.startswith(b'\x7fELF\x01\x01\x01') or struct.unpack_from('<H', data, 18)[0] != 40:
            raise ValueError('Expected ARM ELF32 FAP')
        table = struct.unpack_from('<I', data, 32)[0]
        size, count, names_index = struct.unpack_from('<HHH', data, 46)
        if size != 40 or not 0 < count <= 4096 or names_index >= count or table + count * size > len(data):
            raise ValueError('Invalid ELF sections')
        off, length = struct.unpack_from('<II', data, table + names_index * size + 16)
        if off + length > len(data): raise ValueError('Invalid ELF names')
        names = data[off:off + length]
        for i in range(count):
            name, _, _, _, off, length = struct.unpack_from('<IIIIII', data, table + i * size)
            if names[name:name + 9] == b'.fapmeta\0':
                if length < 85 or off + length > len(data): raise ValueError('Invalid FAP metadata')
                magic, version, minor, major, target = struct.unpack_from('<IIHHH', data, off)
                if (magic, version) != (0x52474448, 1): raise ValueError('Unknown FAP metadata')
                return {'api_version': f'{major}.{minor}', 'hw_target': f'f{target}'}
        raise ValueError('Missing FAP metadata')
    except struct.error as exc:
        raise ValueError('Truncated FAP') from exc

def require_artifact_profile(data, profile):
    actual = artifact_profile(data)
    expected = profile_spec(profile)
    if any(actual[k] != expected[k] for k in actual):
        raise ValueError('FAP does not match selected build target')
    return actual
