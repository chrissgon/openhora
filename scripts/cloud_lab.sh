#!/usr/bin/env bash
# Prepare a cloud container (Linux, root, an egress gateway that re-terminates TLS) for the lab, and run one command in it.
#
# Usage: bash scripts/cloud_lab.sh setup
#        bash scripts/cloud_lab.sh run [--keys lab|interpreter] -- <command> [argument]...
#
# setup   once per container and again after a restart of the machine: starts dockerd, makes the battery user (uid 1001,
#         group docker) with its own clone of this checkout's commit, pulls the published eval image, and gives that user
#         a `docker` that builds the provider images on their pinned bases with the gateway's CA added. No model call, no key.
# run     one command as that user, in its clone. No key is passed unless --keys names a set; a key goes by name, never on a
#         command line and never printed.
# An image built this way trusts the gateway: never push or publish it.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BATTERY=evalrun
BATTERY_UID=1001
CA=/usr/local/share/ca-certificates/egress-gateway-ca-production.crt
DOCKER_PID=/var/run/docker.pid
CONTAINERD_PID=/var/run/docker/containerd/containerd.pid
DOCKERD_LOG=/var/log/dockerd.log
PROC=/proc
die() { echo "Error: $*" >&2; exit 2; }
# drop_stale <pid file> <program>: after a restart of the machine the file stays behind and its id may now be another program's.
drop_stale() {
  [[ -f "$1" ]] || return 0
  local pid; pid="$(cat "$1")"
  [[ "$pid" =~ ^[0-9]+$ && "$(cat "$PROC/$pid/comm" 2>/dev/null)" == "$2" ]] || rm -f "$1"
}
usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; }
[[ $# -gt 0 ]] || { usage >&2; exit 2; }
MODE="$1"; shift
case "$MODE" in --help|-h) usage; exit 0 ;; setup|run) ;; *) die "unknown mode '$MODE'. See --help." ;; esac
[[ "$(uname -s)" == Linux && "$(id -u)" == 0 ]] || die "run it as root in a Linux cloud container"
[[ "$(grep -c 'BEGIN CERTIFICATE' "$CA" 2>/dev/null)" == 1 ]] || die "$CA is not a file with exactly one certificate"

if [[ "$MODE" == setup ]]; then
  [[ $# == 0 ]] || die "setup takes no argument"
  if ! docker info >/dev/null 2>&1; then
    drop_stale "$DOCKER_PID" dockerd
    drop_stale "$CONTAINERD_PID" containerd
    # A cleared environment: the daemon outlives this command, and the battery user can reach it, so it holds no key.
    daemon_env=("PATH=$PATH" "HOME=${HOME:-/root}")
    for name in HTTP_PROXY HTTPS_PROXY NO_PROXY http_proxy https_proxy no_proxy; do
      [[ -z "${!name:-}" ]] || daemon_env+=("$name=${!name}")
    done
    setsid nohup env -i "${daemon_env[@]}" dockerd >"$DOCKERD_LOG" 2>&1 </dev/null &
    for _ in $(seq 60); do docker info >/dev/null 2>&1 && break; sleep 1; done
    docker info >/dev/null 2>&1 || die "dockerd did not start: see $DOCKERD_LOG"
  fi
  id "$BATTERY" >/dev/null 2>&1 || useradd -m -s /bin/bash -u "$BATTERY_UID" -G docker "$BATTERY"
  [[ "$(id -u "$BATTERY")" == "$BATTERY_UID" ]] || die "the user $BATTERY exists with another uid than $BATTERY_UID"
  [[ " $(id -nG "$BATTERY") " == *" docker "* ]] || die "the user $BATTERY is not in the docker group"
  HOME_DIR="$(getent passwd "$BATTERY" | cut -d: -f6)"
  command -v uv >/dev/null || die "uv is not on PATH"
  [[ -x /usr/local/bin/uv ]] || install -m 0755 "$(command -v uv)" /usr/local/bin/uv
  if [[ ! -d "$HOME_DIR/openhora" ]]; then      # cloned as root: git refuses another user's folder
    clone="$HOME_DIR/openhora.new"              # moved into place when it is complete: a stopped setup starts it again
    rm -rf "${HOME_DIR:?}/openhora.new"
    git clone -q "$ROOT" "$clone"
    git -C "$clone" remote set-url origin "$(git -C "$ROOT" remote get-url origin)"
    bash "$clone/scripts/install-hooks.sh" >&2
    mv "$clone" "$HOME_DIR/openhora"
  fi
  mkdir -p "$HOME_DIR/tmp" "$HOME_DIR/state" "$HOME_DIR/bin" "$HOME_DIR/ca-base"
  python3 "$ROOT/scripts/image_lock.py" pull >&2
  # The provider images: the same Dockerfiles and definition hash, on a base that also trusts the gateway. No ENV: a run would see it.
  cp "$CA" "$HOME_DIR/ca-base/extra-ca.crt"
  printf '[global]\ncert = /usr/local/share/ca-certificates/extra-ca.crt\n' > "$HOME_DIR/ca-base/pip.conf"
  contexts=()
  for base in $(grep -hoE '^FROM debian@sha256:[0-9a-f]{64}' "$ROOT"/providers/*/Dockerfile | cut -d' ' -f2 | sort -u); do
    tag="openhora-ca-base:${base:14:12}"
    printf 'FROM %s\nCOPY extra-ca.crt /usr/local/share/ca-certificates/extra-ca.crt\nCOPY pip.conf /etc/pip.conf\n' "$base" \
      | docker build -q -t "$tag" -f - "$HOME_DIR/ca-base" >&2 \
      || die "$base did not build with the gateway's CA. If Docker says 401 'incorrect username or password' for Docker Hub, the environment's saved auth.docker.io credential is wrong: fix it in the environment's settings."
    contexts+=(--build-context "$base=docker-image://$tag")
  done
  { printf '#!/bin/bash\n[[ "${1:-}" == build ]] || exec %q "$@"\nshift\nexec %q build' "$(command -v docker)" "$(command -v docker)"
    printf ' %q' "${contexts[@]}"; printf ' "$@"\n'; } > "$HOME_DIR/bin/docker"
  chmod 0755 "$HOME_DIR/bin/docker"
  chown -R "$BATTERY:" "$HOME_DIR"
  bash "$0" run -- python3 evals/executor.py ensure
  exit 0
fi

KEYS=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --keys) KEYS="${2:-}"; [[ "$KEYS" == lab || "$KEYS" == interpreter ]] || die "--keys is lab or interpreter"; shift 2 ;;
    --) shift; break ;;
    *) die "unknown option '$1' (put -- before the command)" ;;
  esac
done
[[ $# -gt 0 ]] || die "no command"
HOME_DIR="$(getent passwd "$BATTERY" | cut -d: -f6)"
[[ -d "$HOME_DIR/openhora" ]] || die "run setup first"
export TMPDIR="$HOME_DIR/tmp" OPENHORA_STATE_DIR="$HOME_DIR/state" WB_EVAL_EXTRA_CA="$CA" SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
export PASS_PATH="$HOME_DIR/bin:$PATH"
names="TMPDIR,OPENHORA_STATE_DIR,WB_EVAL_EXTRA_CA,SSL_CERT_FILE,PASS_PATH"
if [[ -n "$KEYS" ]]; then
  export CLAUDE_CODE_OAUTH_TOKEN="${CLAUDE_OAUTH_API_KEY:-}"; names+=",CLAUDE_CODE_OAUTH_TOKEN"
  if [[ "$KEYS" == lab ]]; then names+=",OPENROUTER_API_KEY,EXA_API_KEY"
  else export WB_RUNTIME_KEY_OPENROUTER_API_KEY="${OPENROUTER_API_KEY:-}"; names+=",WB_RUNTIME_KEY_OPENROUTER_API_KEY"; fi
fi
exec runuser -l "$BATTERY" -w "$names" -c "export PATH=\"\$PASS_PATH\"; cd ~/openhora && exec $(printf '%q ' "$@")"
