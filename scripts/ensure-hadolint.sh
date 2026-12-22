#!/usr/bin/env bash
# Hadolint 2.15.1 as a user binary. The Docker image is unusable when the socket is denied.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
dest="${root}/.local/bin/hadolint"
version="2.15.1"

if [[ -x "$dest" ]] && "$dest" --version 2>/dev/null | grep -q "$version"; then
  exit 0
fi

arch="$(uname -m)"
case "$arch" in
  x86_64)
    asset="hadolint-Linux-x86_64"
    # Release asset hadolint-linux-x86_64 for v2.15.1.
    sha="c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507"
    ;;
  aarch64|arm64)
    asset="hadolint-Linux-arm64"
    # Filled after the x86_64 pin; refuse an unchecked download.
    sha="f6198ef8090f404dbb771abfee086eb8c48ac177f30da7fd3510aca35b344b5d"
    ;;
  *)
    echo "No hay binario de hadolint para ${arch} y Docker no responde." >&2
    exit 1
    ;;
esac

mkdir -p "${root}/.local/bin"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
url="https://github.com/hadolint/hadolint/releases/download/v${version}/${asset}"
# S6506: el binario solo puede bajar por HTTPS, también si GitHub redirige.
curl --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL "$url" -o "$tmp"
if [[ -n "$sha" ]]; then
  echo "${sha}  ${tmp}" | sha256sum -c - >/dev/null
fi
chmod +x "$tmp"
mv "$tmp" "$dest"
trap - EXIT
