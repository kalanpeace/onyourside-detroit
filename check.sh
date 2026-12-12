#!/bin/sh
# ./check.sh is offline. --live also uses paid APIs and headless Brave.
set -eu
cd "$(dirname "$0")"
if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--live" ]; }; then
    echo "Usage: ./check.sh [--live]" >&2
    exit 2
fi
if [ -x .venv/bin/python ]; then
    PATH="$PWD/.venv/bin:$PATH"
    export PATH
fi
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests
if [ "${1:-}" = "--live" ]; then
    python test_pipeline.py --check-sites
    python -m scripts.check_mail
    python -m scripts.check_help
    python eval.py
fi
