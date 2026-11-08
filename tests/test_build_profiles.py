import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

import pytest

from flipperdev.verification import build_profiles as profiles
from flipperdev.harness.workbench_tools import WorkbenchToolExecutor, CompileWithUfbtArgs
from flipperdev.harness.model_contract import NormalizedToolCall


def test_default_profile_preserves_momentum_and_official_requires_explicit_path(monkeypatch):
    assert profiles.profile_spec()['build_profile'] == 'momentum'
    assert profiles.profile_spec()['api_version'] == '87.1'
    monkeypatch.delenv('FLIPPER_OFFICIAL_UFBT_STATE_DIR', raising=False)
    with pytest.raises(ValueError, match='requires an absolute'):
        profiles.configured_target('official-1.5.1')
    with pytest.raises(ValueError, match='Unknown'):
        profiles.profile_spec('latest')


def test_official_sdk_requires_archive_and_exact_deployed_inputs(tmp_path, monkeypatch):
    archive = tmp_path / 'sdk.zip'
    contents = {'sdk_headers/f7_sdk/furi/furi.h': b'header', 'scripts/build.py': b'script', 'lib/a.a': b'library'}
    with ZipFile(archive, 'w') as sdk:
        for name, data in contents.items(): sdk.writestr(name, data)
    for name, data in contents.items():
        path = tmp_path / 'current' / name
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    state = {'file_path': str(archive), 'hw_target': 'f7'}
    with pytest.raises(ValueError, match='hash mismatch'):
        profiles.validate_official_sdk(tmp_path, state)
    monkeypatch.setattr(profiles, 'OFFICIAL_SHA256', hashlib.sha256(archive.read_bytes()).hexdigest())
    assert profiles.validate_official_sdk(tmp_path, state)['git_commit'] == profiles.OFFICIAL_COMMIT
    header = tmp_path / 'current/sdk_headers/f7_sdk/furi/furi.h'
    header.write_bytes(b'changed')
    with pytest.raises(ValueError, match='differs'):
        profiles.validate_official_sdk(tmp_path, state)
    header.write_bytes(b'header')
    extra = tmp_path / 'current/scripts/unpinned.py'; extra.write_text('extra')
    with pytest.raises(ValueError, match='differs'):
        profiles.validate_official_sdk(tmp_path, state)
    extra.unlink(); header.unlink(); header.symlink_to(archive)
    with pytest.raises(ValueError, match='symlink'):
        profiles.validate_official_sdk(tmp_path, state)


@pytest.mark.parametrize('data', [b'', b'not elf', b'\x7fELF\x01\x01\x01' + bytes(80)])
def test_invalid_artifact_cannot_claim_profile(data):
    with pytest.raises(ValueError): profiles.require_artifact_profile(data, 'official-1.5.1')


@pytest.mark.ufbt
@pytest.mark.parametrize('profile', ['momentum', 'official-1.5.1'])
def test_real_profile_build_and_metadata(tmp_path, profile):
    if profile == 'official-1.5.1' and not os.environ.get('FLIPPER_OFFICIAL_UFBT_STATE_DIR'):
        pytest.skip('Explicit provisioned Official SDK required')
    target = profiles.configured_target(profile)
    executor = WorkbenchToolExecutor(tmp_path / 'app', build_profile=profile,
        ufbt_state_dir=Path(target['sdk_state_dir']), enable_rag=False)
    scaffold = executor.execute_tool_call(NormalizedToolCall(call_id='scaffold', tool_name='scaffold_application', arguments={'app_id':'profile_smoke','name':'Profile smoke'}))
    assert scaffold.tool_result.success
    build = executor._compile(CompileWithUfbtArgs(), 'profile-build', {})['build']
    assert build['success'], build
    identity = build['sdk_identity']
    assert identity['build_profile'] == profile
    assert identity['retrieval_corpus_commit'] == profiles.profile_spec()['firmware_commit']
    assert build['sdk_identity_unchanged']
    for artifact in build['fap_artifacts']:
        data = Path(artifact['path']).read_bytes()
        assert profiles.require_artifact_profile(data, profile)['api_version'] == target['api_version']
        with pytest.raises(ValueError, match='selected build target'):
            profiles.require_artifact_profile(data, 'momentum' if profile != 'momentum' else 'official-1.5.1')
    (tmp_path / 'build.json').write_text(json.dumps(build, indent=2))
    executor.expected_sdk_identity = {**identity, 'sdk_state_sha256':'changed'}
    with pytest.raises(ValueError, match='identity selected at run start'):
        executor.sdk_identity()


def fap(api='88.2'):
    import struct
    data = bytearray(256)
    data[:7] = b'\x7fELF\x01\x01\x01'
    struct.pack_into('<H', data, 18, 40)
    struct.pack_into('<I', data, 32, 52)
    struct.pack_into('<HHH', data, 46, 40, 2, 0)
    struct.pack_into('<II', data, 52+16, 132, 10)
    data[132:142] = b'\0.fapmeta\0'
    struct.pack_into('<IIIIII', data, 92, 1, 0, 0, 0, 150, 85)
    major, minor = map(int, api.split('.'))
    struct.pack_into('<IIHHH', data, 150, 0x52474448, 1, minor, major, 7)
    return bytes(data)


def test_studio_target_continue_and_download_binding(tmp_path, monkeypatch):
    import threading
    import urllib.request
    import urllib.error
    from http.server import ThreadingHTTPServer
    from flipperdev.studio import server as studio
    from flipperdev.studio.state import save, read
    targets = {p: {**profiles.profile_spec(p), 'sdk_state_dir': str(tmp_path / p)} for p in ('momentum', 'official-1.5.1')}
    monkeypatch.setattr(studio, 'configured_target', lambda p='momentum': targets[p])
    monkeypatch.setattr(studio, 'launch', lambda *a: None)
    # Target/download binding is offline; endpoint readiness has its own tests.
    monkeypatch.setattr(studio, 'check_ready', lambda config: {'ready': True})
    cloud = 'c' * 32
    save(tmp_path/'cloud.json', {'id':cloud, 'cap':5})
    save(tmp_path/'sessions'/cloud/'status.json', {'state':'ready', 'pid':os.getpid()})
    server = ThreadingHTTPServer(('127.0.0.1',0), studio.make_handler(tmp_path,'token'))
    thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    def post(data):
        request = urllib.request.Request(base+'/api/run/start', data=json.dumps(data).encode(), headers={'X-Studio-Token':'token'})
        with urllib.request.urlopen(request) as response: assert response.status == 200
    try:
        post({'prompt':'Timer', 'build_profile':'official-1.5.1'})
        parent = next((tmp_path/'runs').iterdir())
        config = read(parent/'config.json')
        assert config['build_target'] == targets['official-1.5.1']
        assert config['cloud_session_id'] == cloud
        save(parent/'status.json', {'state':'passed','verified_success':True})
        (parent/'workspace/dist').mkdir(parents=True)
        (parent/'workspace/main.c').write_text('source')
        path = parent/'workspace/dist/timer.fap';path.write_bytes(fap())
        manifest = [{'path':'workspace/dist/timer.fap','sha256':hashlib.sha256(fap()).hexdigest(), 'build_target':config['build_target'],'sdk_identity':{'build_profile':'official-1.5.1'},'target':profiles.artifact_profile(fap())}]
        save(parent/'artifacts.json', manifest)
        save(parent/'build_target.json',{'target':config['build_target'],'sdk_identity':manifest[0]['sdk_identity']})
        url = base+f'/api/download?id={parent.name}&path=workspace/dist/timer.fap'
        with urllib.request.urlopen(url) as response: assert response.read() == fap()
        manifest[0]['sdk_identity'] = {'build_profile':'momentum'};save(parent/'artifacts.json',manifest)
        with pytest.raises(urllib.error.HTTPError): urllib.request.urlopen(url)
        manifest[0]['sdk_identity'] = {'build_profile':'official-1.5.1'}
        manifest[0]['target']['api_version'] = '87.1';save(parent/'artifacts.json',manifest)
        with pytest.raises(urllib.error.HTTPError): urllib.request.urlopen(url)
        post({'prompt':'Make it 20 seconds', 'parent':parent.name, 'build_profile':'momentum'})
        child = next(p for p in (tmp_path/'runs').iterdir() if p != parent)
        assert read(child/'config.json')['build_target'] == config['build_target']
        assert (child/'workspace/main.c').read_text() == 'source'
        assert not (child/'workspace/dist/timer.fap').exists()
    finally:
        server.shutdown();server.server_close()


def test_private_sdk_never_imports_substituted_valid_bytecode(tmp_path, monkeypatch):
    import importlib._bootstrap_external
    import importlib.util
    import subprocess
    import sys
    source = b"value = 'clean'\n"
    sdk = tmp_path/'user-sdk'
    module = sdk/'current/scripts/cache_probe.py'
    module.parent.mkdir(parents=True)
    module.write_bytes(source)
    archive = tmp_path/'sdk.zip'
    with ZipFile(archive,'w') as z: z.writestr('scripts/cache_probe.py',source)
    monkeypatch.setattr(profiles,'OFFICIAL_SHA256',hashlib.sha256(archive.read_bytes()).hexdigest())
    state = {'file_path':str(archive),'hw_target':'f7'}
    (sdk/'current/ufbt_state.json').write_text(json.dumps(state))
    (sdk/'toolchain').mkdir()
    cache = Path(importlib.util.cache_from_source(str(module)))
    cache.parent.mkdir()
    # Timestamp/size-valid header authenticates unchanged source but cached code differs.
    substituted = importlib._bootstrap_external._code_to_timestamp_pyc(
        compile("value = 'substituted'\n", str(module), 'exec'),
        int(module.stat().st_mtime), len(source))
    cache.write_bytes(substituted)
    def imported(root):
        code = 'import sys;sys.path.insert(0,sys.argv[1]);import cache_probe;print(cache_probe.value)'
        return subprocess.check_output([sys.executable,'-I','-c',code,str(root/'current/scripts')],text=True).strip()
    assert imported(sdk) == 'substituted'  # Original attack is genuinely executable.
    profiles.validate_official_sdk(sdk,state)
    private = profiles.prepare_official_build_state(sdk,tmp_path/'private-sdk')
    assert not list((private/'current').rglob('*.pyc'))
    assert imported(private) == 'clean'
    assert cache.read_bytes() == substituted  # Never clean or rewrite the user's caches.
    assert module.read_bytes() == source
