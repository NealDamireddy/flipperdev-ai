#!/usr/bin/env python3
"""Stage the pinned Flipp Pomodoro source and apply hardware test isolation."""

import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    subprocess.run(
        ["shasum", "-a", "256", "--check", "--status", "upstream.sha256"],
        cwd=HERE,
        check=True,
    )
    project = HERE / ".local" / "staged" / "hw_verify_pomodoro"
    shutil.copytree(HERE / "upstream" / "flipp_pomodoro", project, dirs_exist_ok=True)
    shutil.copyfile(HERE / "upstream" / "LICENSE.md", project / "LICENSE.md")
    subprocess.run(
        ["patch", "--batch", "--forward", "-s", "-p1", "-i", str(HERE / "isolation.diff")],
        cwd=project,
        check=True,
    )
    print(project)


if __name__ == "__main__":
    main()
