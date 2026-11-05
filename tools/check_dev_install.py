"""Check an installed FlipperDev distribution without checkout import paths.

Run with the Python environment containing the built wheel and its test extra.
No model, cloud, SDK, or device operations are performed.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile


CHECK = r'''
import importlib.metadata
import importlib.util
from pathlib import Path
import sysconfig

import flipperdev
from flipperdev.config import CONFIG_DIR, PROJECT_ROOT, load_corpus_filter, load_firmware_pin
from flipperdev.studio.server import STATIC
from flipperdev.studio.state import ROOT

site_packages = Path(sysconfig.get_path("purelib")).resolve()
assert Path(flipperdev.__file__).resolve().is_relative_to(site_packages), flipperdev.__file__
assert importlib.util.find_spec("flipper_hardware") is None
assert ROOT == PROJECT_ROOT == Path.cwd().resolve(), (ROOT, PROJECT_ROOT)
assert CONFIG_DIR.is_relative_to(site_packages), CONFIG_DIR
assert load_firmware_pin().pin_version >= 1
assert load_corpus_filter().allowed_extensions
for name in ("app.js", "index.html", "style.css"):
    assert (STATIC / name).stat().st_size > 0, name
entry_points = importlib.metadata.distribution("flipperdev-ai").entry_points
assert entry_points
assert all(ep.name.startswith("flipperdev-") for ep in entry_points), entry_points
print(flipperdev.__file__)
'''


def main() -> None:
    from importlib.metadata import distribution

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("FLIPPERDEV_ROOT", None)
    with tempfile.TemporaryDirectory(prefix="flipperdev-install-") as directory:
        subprocess.run([sys.executable, "-I", "-c", CHECK], cwd=directory, env=env, check=True)
        for entry in distribution("flipperdev-ai").entry_points:
            executable = Path(sys.executable).parent / entry.name
            subprocess.run([str(executable), "--help"], cwd=directory, env=env,
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    print("Installed FlipperDev configs, static assets, CLI help, and hardware isolation passed.")


if __name__ == "__main__":
    main()
