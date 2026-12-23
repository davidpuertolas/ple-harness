#!/bin/bash
# Build step: Claude Code (pinned) and the Python venv, all under /opt/harness.
set -euo pipefail
cd "$(dirname "$0")"
npm ci --no-audit --no-fund
uv venv --python 3.12 /opt/harness/venv
uv pip install --python /opt/harness/venv/bin/python -r requirements.txt
"$PWD/node_modules/.bin/claude" --version
