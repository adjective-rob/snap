#!/bin/bash
# Run the end-to-end tests against a Linux Snap binary, isolated from your
# desktop and your ~/.snap. Needs Docker.
#
#   tests/e2e/run.sh app/src-tauri/target/release/snap          # everything
#   tests/e2e/run.sh path/to/snap-linux-x86_64 wl_ sec_         # name filters
#   tests/e2e/run.sh path/to/snap --repeat 200 x11_escape        # hunt a rare failure
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
[ -f "${1:-}" ] || { echo "usage: $0 SNAP_BINARY [--repeat N] [NAME_FILTER...]" >&2; exit 2; }
BIN="$(readlink -f "$1")"; shift
# Send only the files the image needs. Docker's older builder ignores
# Dockerfile.dockerignore and would upload the whole repo, build output included.
tar -C "$ROOT" -c tests/e2e mcp-server/server.py \
    | docker build -q -t snap-e2e -f tests/e2e/Dockerfile - >/dev/null
# No network: the app must work offline, and must not be able to phone home.
# SYS_PTRACE is for strace in sec_no_internet_sockets.
exec docker run --rm --network none --cap-drop ALL --cap-add SYS_PTRACE \
    --security-opt no-new-privileges --shm-size 512m \
    -v "$BIN:/snap-bin/snap:ro" snap-e2e "$@"
