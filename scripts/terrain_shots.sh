#!/usr/bin/env bash
# Serialised in-game close-zoom screenshots for the terrain-fidelity lane.
# Usage: scripts/terrain_shots.sh <out_dir> <mod> <probe_dir>...
# One launch per probe, all under the shared CK3 lock (another lane launches the
# game too). Replaces claudespace/scripts/ck3_probe_shots.sh, whose marker wait
# matches the PREVIOUS run's stale debug.log and then screenshots a game that is
# not up yet ("screenshot failed" on 2026-12-02): here the marker only counts if
# debug.log is newer than the launch.
set -uo pipefail
OUT="$(realpath -m "${1:?out}")"; MOD="${2:?mod}"; shift 2
C=/home/cvdbdo/git/paradox/ck3/claudespace
if [ -z "${TF_LOCKED:-}" ]; then TF_LOCKED=1 exec flock /tmp/claude-1000/ck3.lock "$0" "$OUT" "$MOD" "$@"; fi
# shellcheck source=/dev/null
. "$C/scripts/ck3_paths.sh"
AFTER="${TF_AFTER:-70}"
mkdir -p "$OUT"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" WAYLAND_DISPLAY=ck3-headless
for probe in "$@"; do
  name=$(basename "$probe"); name=${name#probe_}
  log="$OUT/soak_${MOD}_${name}.log"
  stamp=$(mktemp); sleep 1
  "$C/scripts/ck3_soak.sh" "$MOD" --extra "$probe" --secs 170 --tag "$name" > "$log" 2>&1 &
  soak=$!
  t0=$(date +%s)
  until [ "$CK3_LOGS/debug.log" -nt "$stamp" ] && grep -aq "Setting idler 'In Game'" "$CK3_LOGS/debug.log" 2>/dev/null; do
    sleep 4; [ $(( $(date +%s) - t0 )) -gt 400 ] && { echo "$name: no In Game in 400 s" >&2; break; }
  done
  sleep "$AFTER"
  ok=0; tmp=$(mktemp -d)
  for try in 1 2 3 4 5 6; do
    ( cd "$tmp" && script -qec "weston-screenshooter" /dev/null >> "$OUT/shot_${name}.err" 2>&1 )
    if ls "$tmp"/*.png >/dev/null 2>&1; then ok=1; break; fi
    sleep 5
  done
  if [ "$ok" = 1 ]; then mv "$tmp"/*.png "$OUT/${MOD}_${name}.png"; echo "$name: ${MOD}_${name}.png"; else echo "$name: screenshot failed"; fi
  rmdir "$tmp" 2>/dev/null; rm -f "$stamp"
  wait "$soak"; grep -ao "soak .*" "$log" | tail -1
done
