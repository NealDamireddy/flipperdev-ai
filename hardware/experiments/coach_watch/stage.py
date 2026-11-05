#!/usr/bin/env python3
"""Stage one Coach Watch build input and print its path."""

import argparse
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_IDS = {"baseline": "hw_verify_coach_base", "repaired": "hw_verify_coach_fixed"}
TITLES = {"baseline": "Coach Verify Base", "repaired": "Coach Verify Fixed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", choices=APP_IDS)
    parser.add_argument("namespace", choices=("normal", "failure"))
    args = parser.parse_args()
    app_id = APP_IDS[args.revision]
    title = TITLES[args.revision]
    if args.namespace == "failure":
        app_id += "_fail"
        title += " Fail"

    upstream = HERE / "upstream"
    source = (HERE / args.revision / "coach_watch.c").read_text()
    source = source.replace(
        '"/ext/apps_data/coach_watch"', f'"/ext/apps_data/hw_verify_coach_{args.namespace}"'
    )
    manifest = (upstream / "application.fam").read_text()
    manifest = manifest.replace('appid="coach_watch"', f'appid="{app_id}"')
    manifest = manifest.replace('name="Coach Watch"', f'name="{title}"')

    project = HERE / ".local" / "staged" / app_id
    project.mkdir(parents=True, exist_ok=True)
    (project / "coach_watch.c").write_text(source)
    (project / "application.fam").write_text(manifest)
    for name in ("coach_watch.png", "LICENSE"):
        shutil.copyfile(upstream / name, project / name)
    print(project)


if __name__ == "__main__":
    main()
