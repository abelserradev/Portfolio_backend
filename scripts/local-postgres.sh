#!/usr/bin/env bash
# Postgres de usuario en 5433 cuando Docker no está disponible. No toca la base de Coolify.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
state="${root}/.local"
prefix="${state}/pgsql"
data="${state}/pgdata"
sock="${state}/pg-socket"
marker="${state}/postgres.by-init"
log="${state}/postgres.log"
port="5433"
host="127.0.0.1"

pg_bin_dir() {
  local bin
  bin="$(find "$prefix" -type f -name postgres 2>/dev/null | head -n 1 || true)"
  [[ -n "$bin" ]] || return 1
  dirname "$bin"
}

export_pg_env() {
  local bindir libdir
  bindir="$(pg_bin_dir)"
  libdir="${prefix}/usr/lib/x86_64-linux-gnu"
  if [[ ! -d "$libdir" ]]; then
    libdir="${prefix}/usr/lib/aarch64-linux-gnu"
  fi
  export PATH="${bindir}:${PATH}"
  if [[ -d "$libdir" ]]; then
    export LD_LIBRARY_PATH="${libdir}:${LD_LIBRARY_PATH:-}"
  fi
}

download_debs() {
  command -v apt-get >/dev/null
  command -v dpkg-deb >/dev/null
  local server client debdir
  server="$(apt-cache depends postgresql | awk '$1=="Depends:" && $2 ~ /^postgresql-[0-9]+$/ {print $2; exit}')"
  [[ -n "$server" ]] || {
    echo "No pude resolver el paquete postgresql-N para extraer un Postgres de usuario." >&2
    exit 1
  }
  client="postgresql-client-${server#postgresql-}"
  debdir="${state}/pg-debs"
  mkdir -p "$debdir" "$prefix"
  # apt-get download no pide root; dpkg-deb -x tampoco instala en el sistema.
  ( cd "$debdir" && apt-get download "$server" "$client" libpq5 )
  local deb
  for deb in "$debdir"/*.deb; do
    dpkg-deb -x "$deb" "$prefix"
  done
}

prepare() {
  mkdir -p "$state" "$sock"
  if ! pg_bin_dir >/dev/null; then
    if command -v initdb >/dev/null 2>&1 && command -v pg_ctl >/dev/null 2>&1; then
      : # Host tools, if someone installed them without Docker.
    else
      download_debs
    fi
  fi
  if pg_bin_dir >/dev/null; then
    export_pg_env
  fi
  command -v initdb >/dev/null
  command -v pg_ctl >/dev/null
  if [[ ! -f "${data}/PG_VERSION" ]]; then
    local pw="${state}/pg-pw"
    # Local-only role, same credentials as docker-compose.local.yml.example.
    printf 'postgres\n' >"$pw"
    chmod 600 "$pw"
    initdb -D "$data" -U postgres --auth-local=trust --auth-host=scram-sha-256 --pwfile="$pw" >/dev/null
    rm -f "$pw"
  fi
}

listening() {
  timeout 1 bash -c "echo >/dev/tcp/${host}/${port}" >/dev/null 2>&1
}

start_pg() {
  if listening; then
    return 0
  fi
  prepare
  pg_ctl -D "$data" -o "-p ${port} -h ${host} -k ${sock}" -l "$log" start >/dev/null
  local _
  for _ in $(seq 1 30); do
    if listening; then
      printf '1\n' >"$marker"
      return 0
    fi
    sleep 0.2
  done
  echo "Postgres de usuario no respondió en ${host}:${port}. Revisa ${log}." >&2
  exit 1
}

stop_pg() {
  if [[ ! -f "$marker" ]]; then
    return 0
  fi
  if pg_bin_dir >/dev/null; then
    export_pg_env
  fi
  if [[ -f "${data}/postmaster.pid" ]] && command -v pg_ctl >/dev/null 2>&1; then
    pg_ctl -D "$data" stop >/dev/null || true
  fi
  rm -f "$marker"
}

case "${1:-}" in
  prepare) prepare ;;
  start) start_pg ;;
  stop) stop_pg ;;
  *)
    echo "Uso: scripts/local-postgres.sh prepare|start|stop" >&2
    exit 1
    ;;
esac
