"""Exercise the real build runner with harmless local compiler stand-ins."""
import hashlib
import shlex
import sys

import pytest

from flipperdev.harness import sandbox_tools


@pytest.fixture
def runner(tmp_path, monkeypatch):
    root = tmp_path / 'application'
    root.mkdir()
    script = tmp_path / 'compiler.py'
    executable = tmp_path / 'ufbt-fixture'
    executable.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' ' + shlex.quote(str(script)) + '\n')
    executable.chmod(0o755)
    monkeypatch.setattr(sandbox_tools, 'ufbt_executable', lambda: executable)
    monkeypatch.setattr(sandbox_tools.shutil, 'which', lambda _: None)

    def run(body='pass'):
        script.write_text('from pathlib import Path\n' + body + '\n')
        return sandbox_tools.run_isolated_ufbt_build(root, state_dir=tmp_path / 'sdk')

    return root, run


@pytest.mark.parametrize('prior_path', ['old.fap', 'inputs/old.fap', 'inputs/dist/old.fap'])
def test_preexisting_input_fap_is_preserved_but_not_accepted(runner, prior_path):
    root, run = runner
    old = root / prior_path
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_bytes(b'previous input')
    result = run()
    assert result['returncode'] == 0
    assert not result['success'] and result['fap_artifacts'] == []
    assert old.read_bytes() == b'previous input'


def test_prior_dist_is_cleared_before_zero_output_build(runner):
    root, run = runner
    (root / 'dist/nested').mkdir(parents=True)
    (root / 'dist/nested/prior.fap').write_bytes(b'stale')
    result = run('assert not Path("dist").exists()')
    assert result['returncode'] == 0
    assert not result['success'] and result['fap_artifacts'] == []
    assert not (root / 'dist').exists()


def test_fresh_dist_outputs_are_accepted_without_input_artifacts(runner):
    root, run = runner
    (root / 'input.fap').write_bytes(b'keep')
    (root / 'dist').mkdir()
    (root / 'dist/old.fap').write_bytes(b'stale')
    result = run('assert not Path("dist").exists()\n'
                 'Path("dist/nested").mkdir(parents=True)\n'
                 'Path("dist/nested/new.fap").write_bytes(b"fresh")')
    assert result['success']
    assert result['fap_artifacts'] == [{
        'rel_path': 'dist/nested/new.fap', 'size_bytes': 5,
        'sha256': hashlib.sha256(b'fresh').hexdigest(),
    }]
    assert (root / 'input.fap').read_bytes() == b'keep'
    assert not (root / 'dist/old.fap').exists()


@pytest.mark.parametrize('output', ['file_symlink', 'directory_symlink', 'root_symlink', 'fifo'])
def test_indirect_or_nonregular_outputs_cannot_supply_artifact(runner, output):
    root, run = runner
    (root / 'inputs').mkdir()
    (root / 'inputs/old.fap').write_bytes(b'input')
    bodies = {
        'file_symlink': 'Path("dist").mkdir()\nPath("dist/new.fap").symlink_to("../inputs/old.fap")',
        'directory_symlink': 'Path("dist").mkdir()\nPath("dist/nested").symlink_to("../inputs", target_is_directory=True)',
        'root_symlink': 'Path("dist").symlink_to("inputs", target_is_directory=True)',
        'fifo': 'import os\nPath("dist").mkdir()\nos.mkfifo("dist/new.fap")',
    }
    result = run(bodies[output])
    assert result['returncode'] == 0
    assert not result['success'] and result['fap_artifacts'] == []
    assert (root / 'inputs/old.fap').read_bytes() == b'input'


@pytest.mark.parametrize('kind', ['file', 'symlink'])
def test_unsafe_preexisting_dist_fails_before_compiler_and_preserves_target(runner, kind):
    root, run = runner
    (root / 'inputs').mkdir()
    (root / 'inputs/old.fap').write_bytes(b'input')
    if kind == 'file':
        (root / 'dist').write_bytes(b'keep')
    else:
        (root / 'dist').symlink_to(root / 'inputs', target_is_directory=True)
    with pytest.raises(sandbox_tools.SandboxViolationError, match='Build output dist'):
        run('Path("compiler_ran").touch()')
    assert not (root / 'compiler_ran').exists()
    assert (root / 'inputs/old.fap').read_bytes() == b'input'
    if kind == 'file':
        assert (root / 'dist').read_bytes() == b'keep'
