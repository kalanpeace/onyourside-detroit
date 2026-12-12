#!/bin/sh
# Run from a fresh clone with local credentials. No deployment and no automatic browser.
set -eu
cd "$(dirname "$0")"
if ! test -x .venv/bin/python; then
  python3 -m venv .venv
fi
if .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
else
  uv pip install --python .venv/bin/python -r requirements.txt
fi
if ! test -f .env && { test -z "${ANTHROPIC_API_KEY:-}" || test -z "${TAVILY_API_KEY:-}"; }; then
  (umask 077 && cp .env.example .env)
  echo 'Add both API keys to .env, then run ./start.sh again.'
  exit 1
fi
.venv/bin/python -m http.server 3001 --bind 127.0.0.1 --directory demo &
guide_pid=$!
trap 'kill "$guide_pid" 2>/dev/null || true' EXIT
.venv/bin/streamlit run app.py "$@"
