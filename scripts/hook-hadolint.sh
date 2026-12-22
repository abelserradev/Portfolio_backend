#!/usr/bin/env bash
# Same Dockerfile gate whether or not this user can talk to Docker.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
dockerfile="${root}/Dockerfile"
# warning matches the previous local hook; CI docker.yml still fails only on error.
args=(--failure-threshold=warning --ignore=DL3008)

if command -v hadolint >/dev/null 2>&1; then
  exec hadolint "${args[@]}" "$dockerfile"
fi
if [[ -x "${root}/.local/bin/hadolint" ]]; then
  exec "${root}/.local/bin/hadolint" "${args[@]}" "$dockerfile"
fi

if docker info >/dev/null 2>&1; then
  docker run --rm -i hadolint/hadolint:v2.15.1 hadolint "${args[@]}" - <"$dockerfile"
  exit $?
fi

"${root}/scripts/ensure-hadolint.sh"
exec "${root}/.local/bin/hadolint" "${args[@]}" "$dockerfile"
