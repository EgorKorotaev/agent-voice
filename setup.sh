#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v uv >/dev/null || { echo 'Install uv in your user account first.' >&2; exit 1; }
uv sync --locked --python 3.12
uv pip check --python .venv/bin/python
.venv/bin/python -I -m agent_voice.install
