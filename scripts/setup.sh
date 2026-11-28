#!/usr/bin/env bash
# Create .venv with a supported Python (3.11 or 3.12) and install dev dependencies.
# The pinned pydantic/langchain versions have no wheels for Python 3.13+.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 "$ROOT/.venv"
    uv pip install --python "$ROOT/.venv/bin/python" -r "$ROOT/requirements-dev.txt"
else
    PY="$(command -v python3.12 || command -v python3.11 || true)"
    if [ -z "$PY" ]; then
        echo "Need Python 3.11 or 3.12 (or uv) to install the pinned dependencies." >&2
        exit 1
    fi
    "$PY" -m venv "$ROOT/.venv"
    "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements-dev.txt"
fi

echo "Done. Run tests with: $ROOT/.venv/bin/python -m pytest -q"
