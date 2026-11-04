#!/bin/zsh
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo 'Missing .venv. Install this repository into a Python virtual environment first.'
  exit 1
fi
exec .venv/bin/python -m flipperdev.studio.server --open
