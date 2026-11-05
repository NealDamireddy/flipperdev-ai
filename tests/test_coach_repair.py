"""Compile the app's save and input handlers against deterministic storage faults."""

import shutil
import subprocess
from pathlib import Path

import pytest


EXPERIMENT = Path(__file__).resolve().parents[1] / "experiments" / "coach_watch"


def test_coach_storage_faults(tmp_path):
    compiler = shutil.which("cc")
    if compiler is None:
        pytest.skip("native C compiler required for Coach Watch storage faults")
    source = (EXPERIMENT / "repaired" / "coach_watch.c").read_text()
    handlers = (
        source[source.index("static bool write_line("):source.index("static void load_history(")]
        + source[source.index("static void handle_timer("):source.index("static void handle_history(")]
    )
    fixture = (EXPERIMENT / "storage_faults.c").read_text()
    translation_unit = tmp_path / "storage_faults.c"
    translation_unit.write_text(fixture.replace("/* APP_HANDLERS */", handlers))
    executable = tmp_path / "storage_faults"
    build = subprocess.run(
        [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", str(translation_unit), "-o", str(executable)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(executable)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
