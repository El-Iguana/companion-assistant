#!/usr/bin/env bash
# ============================================================
# Pantheon assistant — Podman run script
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE="localhost/companion-assistant:latest"
CONTAINER="companion-assistant"
NETWORK="ai-net"
# Loopback only: the login (pytincture over plain HTTP) refuses anything else. Container and
# host use the same number because it is also the page's origin.
PORT="7867"
# HTTPS for other devices' microphones (#7): browsers allow the mic only over https:// or on
# this computer's own address. The certificate covers this computer's name, NAME.local and its
# private IPv4 addresses (pantheon_web/tls.py drops anything else); devices trust Cantinero's
# local CA once, from http://NAME.local:7867/ca. HTTPS_PORT=0 turns it off.
HTTPS_PORT="${HTTPS_PORT:-7868}"
HOST_SHORT="$(hostname -s 2>/dev/null || hostname)"
TLS_NAMES="$HOST_SHORT $HOST_SHORT.local $(hostname -I 2>/dev/null)"
HTTPS_ARG=()
[[ "$HTTPS_PORT" != "0" ]] && HTTPS_ARG=(-p "${HTTPS_PORT}:${HTTPS_PORT}")

REBUILD=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --rebuild|-r) REBUILD=1; shift ;;
    --port|-p)    PORT="$2"; shift 2 ;;
    --help|-h)
      echo "Usage: $0 [--rebuild] [--port PORT]"
      exit 0 ;;
    *) echo "Unknown flag: $1"; exit 1 ;;
  esac
done

if [[ "$REBUILD" -eq 1 ]] || ! podman image exists "$IMAGE"; then
  echo "==> Building image $IMAGE …"
  # amd64 pinned HERE (the workstation's build), not in the Containerfile: compose installs
  # on other machines — Apple Silicon included — must keep building for their own arch. The
  # pin is what keeps a wrongly-cached base from slipping in: a python:3.12-slim pulled as
  # arm64 once had Iguana's container running under emulation (2026-10-27).
  podman build --format docker --platform linux/amd64 \
    -t "$IMAGE" -f "$SCRIPT_DIR/Containerfile" "$SCRIPT_DIR"
fi

if podman container exists "$CONTAINER"; then
  echo "==> Removing existing container $CONTAINER …"
  podman rm -f "$CONTAINER"
fi

mkdir -p "$SCRIPT_DIR"/data/{auth,u,vrm}

# The models you import and the dance clips you add live in the JotunheimPress user data root,
# not in this repo: <root>/companion-assistant/{models,dance}/ (services/userdata.py).
# Accounts, characters, sessions and memory stay in data/. The stack passes
# JOTUNHEIM_USER_ROOT; run by hand it is ~/jotunheimPress. Only the root is made here (podman
# can't mount a missing folder); the app makes its folders on the first import.
USER_ROOT="${JOTUNHEIM_USER_ROOT:-$HOME/jotunheimPress}"
mkdir -p "$USER_ROOT"
MINE="$USER_ROOT/companion-assistant"

# Once: imports an older version kept in data/ move to the user's folders. The bundled
# models and clips stay (they are seeded into data/, marked .seeded-<name>). A name already
# there stays in data/ and is named, never overwritten; the app still finds it there.
move_mine() {   # $1 = data/ folder, $2 = destination, $3 = glob, $4 = bundled names
  local src="$1" dest="$2" pat="$3" bundled=" $4 " f n moved=0
  [[ -d "$src" ]] || return 0
  shopt -s nullglob
  for f in "$src"/$pat; do
    n="$(basename "$f")"
    [[ -f "$f" && ! -e "$src/.seeded-$n" && "$bundled" != *" $n "* ]] || continue
    mkdir -p "$dest"
    if [[ -e "$dest/$n" ]]; then
      echo "!!  ${src#"$SCRIPT_DIR"/}/$n not moved: $dest already has a file by that name" >&2
      continue
    fi
    mv -n "$f" "$dest/" && moved=$((moved + 1))
  done
  shopt -u nullglob
  [[ "$moved" -gt 0 ]] && echo "==> Moved $moved file(s) from ${src#"$SCRIPT_DIR"/} to $dest"
  return 0
}
BUNDLED_DANCE="$(cd "$SCRIPT_DIR/seed/dance" 2>/dev/null && ls -- *.json 2>/dev/null | tr '\n' ' ')"
move_mine "$SCRIPT_DIR/data/vrm" "$MINE/models" '*.vrm' "baseline.vrm pix.vrm"
move_mine "$SCRIPT_DIR/data/dance" "$MINE/dance" '*.json' "$BUNDLED_DANCE"

# KoboldCPP by name on ai-stack's network, else on this computer.
if podman network exists "$NETWORK"; then
  NET_ARG="--network=$NETWORK"
  KOBOLD_URL="http://koboldcpp:5001"
  echo "==> Joining network: $NETWORK (backends reachable by container name)"
else
  NET_ARG="--network=host"
  KOBOLD_URL="http://localhost:5001"
  echo "==> Network '$NETWORK' not found; falling back to host networking"
fi

# First-run admin password. Forwarded only if you set it; otherwise the app mints a
# random one and prints it (podman logs companion-assistant) + writes data/auth/INITIAL_PASSWORD.
SEED_ARG=()
if [[ -n "${COMPANION_ADMIN_PASSWORD:-}" ]]; then
  SEED_ARG=(-e "COMPANION_ADMIN_PASSWORD=${COMPANION_ADMIN_PASSWORD}")
  echo "==> Seeding the admin password from COMPANION_ADMIN_PASSWORD (first run only)"
fi

# Timezone. The container clock is NOT wrong — it shares the host kernel, so the instant
# is identical. But the image ships no TZ and /etc/localtime -> Etc/UTC, so everything the
# app renders as local time came out in UTC: `created_at` on cards/sessions/memories, log
# lines, and what an assistant character answers when asked the time (5pm EDT -> "9pm").
# Derived from the host rather than hardcoded, so it follows the machine; override by
# exporting TZ. tzdata is present in the image, so the zone name resolves.
TZ_VAL="${TZ:-$(timedatectl show -p Timezone --value 2>/dev/null || cat /etc/timezone 2>/dev/null || echo UTC)}"
echo "==> Timezone: $TZ_VAL"

# Piper TTS voices (shared, read-only) — skipped if the dir isn't there.
PIPER_SRC="$(dirname "$SCRIPT_DIR")/jarvis"
# The DJ skill finds the Orpheus media server on the LAN. The container can't see the
# host's network, so pass the LAN range (as TZ is derived from the host), and
# ORPHEUS_MEDIA_URL if it's set here, to skip the scan.
LAN_CIDR="$(ip -o -f inet addr show scope global 2>/dev/null | awk '{print $4; exit}')"
MEDIA_ARG=(-e "ORPHEUS_MEDIA_SCAN_CIDR=${ORPHEUS_MEDIA_SCAN_CIDR:-$LAN_CIDR}")
if [[ -n "${ORPHEUS_MEDIA_URL:-}" ]]; then
  MEDIA_ARG+=(-e "ORPHEUS_MEDIA_URL=${ORPHEUS_MEDIA_URL}")
fi

PIPER_ARG=()
if [[ -d "$PIPER_SRC" ]]; then
  PIPER_ARG=(-v "$PIPER_SRC:/app/models/piper:ro,z")
  echo "==> Mounting Piper voices from $PIPER_SRC"
fi

echo "==> Starting $CONTAINER on port $PORT …"
podman run -d \
  --name "$CONTAINER" \
  --restart unless-stopped \
  $NET_ARG \
  -p "${PORT}:${PORT}" \
  "${HTTPS_ARG[@]}" \
  -e "PANTHEON_PORT=${PORT}" \
  -e "PANTHEON_HTTPS_PORT=${HTTPS_PORT}" \
  -e "PANTHEON_TLS_NAMES=${TLS_NAMES}" \
  -e "KOBOLD_URL=${KOBOLD_URL}" \
  -e "TZ=${TZ_VAL}" \
  -v "$SCRIPT_DIR/data:/app/data:z" \
  -v "$USER_ROOT:/root/jotunheimPress:z" \
  -e JOTUNHEIM_USER_ROOT=/root/jotunheimPress \
  "${SEED_ARG[@]}" \
  "${PIPER_ARG[@]}" \
  "${MEDIA_ARG[@]}" \
  "$IMAGE"

echo ""
echo "✓  Cantinero is running."
echo "   Open: http://127.0.0.1:${PORT}/   (other devices: http://$(hostname -s).local:${PORT}/)"
if [[ "${HTTPS_PORT}" != "0" ]]; then
  echo "   Voice on other devices: set each up once at http://$(hostname -s).local:${PORT}/ca,"
  echo "   then use https://$(hostname -s).local:${HTTPS_PORT}/"
fi
echo "   Logs: podman logs -f $CONTAINER"
echo "   Stop: podman stop $CONTAINER"
