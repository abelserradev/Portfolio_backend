#!/usr/bin/env bash
# pre-commit language:system hooks must use the repo venv; host python3 lacks pytest/pip-audit.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -x "${root}/.venv/bin/python" ]]; then
  exec "${root}/.venv/bin/python" "$@"
fi
echo "Falta ${root}/.venv. Crea el venv e instala requirements-dev.txt antes del hook." >&2
exit 1
