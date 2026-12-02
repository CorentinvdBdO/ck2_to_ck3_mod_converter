#!/usr/bin/env bash
# Regenerate step `races` only, then screenshot Faerun characters' portraits in the REAL generated mod, one game launch
# per probe (scripts/race_portrait_probe.py), all under the CK3 lock.
#   scripts/race_play_shots.sh <shots dir> [probe dir]    env: PLAY (title to play, default k_innarlith), AFTER (s after In Game, 25)
# Why `-skip -play=<title>`: under `-test` the game starts in observer mode (no player, the event window never opens);
# the library's own probes use `-skip -play=` for a real player (ck3_fantasy_assets/docs/renderer.md "In-game ground truth").
# weston-screenshooter segfaults with the harness env: run it under `env -i` (same doc). The marker only counts when
# debug.log is newer than the launch (a stale file still holds the previous run's 'In Game').
set -uo pipefail
OUT="$(realpath -m "${1:?shots dir}")"; PROBES="${2:-/tmp/claude-1000/rw/probes}"
cd "$(dirname "$0")/.."
C=/home/cvdbdo/git/paradox/ck3/claudespace
MOD=faerun_ck2_to_ck3_converted
if [ -z "${RS_LOCKED:-}" ]; then RS_LOCKED=1 exec flock /tmp/claude-1000/ck3.lock "$0" "$OUT" "$PROBES"; fi
# shellcheck source=/dev/null
. "$C/scripts/ck3_paths.sh"
uv run scripts/clean_step_outputs.py --config addons/faerun/config.toml --steps races || exit 1
uv run ck2ck3 --config addons/faerun/config.toml --steps races --no-evidence || exit 1
PLAY="${PLAY:-k_innarlith}"; AFTER="${AFTER:-25}"; FRAMES="${FRAMES:-6}"
mkdir -p "$OUT"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" WAYLAND_DISPLAY=ck3-headless
DLC="$CK3_USER_DATA/dlc_load.json"
for probe in "$PROBES"/probe_race_b*; do
  name=$(basename "$probe"); name=${name#probe_}
  BAK="$(mktemp)"; cp -f "$DLC" "$BAK"
  "$C/scripts/push_mod.sh" "mods/$MOD" >/dev/null || exit 1
  { grep -v '^path=' "$probe/descriptor.mod"; echo "path=\"$probe\""; } > "$CK3_USER_DATA/mod/ck3_soak_probe.mod"
  tmp="$(mktemp)"; jq --argjson m "[\"mod/$MOD.mod\",\"mod/ck3_soak_probe.mod\"]" '.enabled_mods = $m' "$DLC" > "$tmp" && mv "$tmp" "$DLC"
  t0=$(date +%s)
  "$C/scripts/ck3_launch.sh" "$MOD" --no-enable --headless --debug --timeout 420 --marker "Setting idler 'In Game'" \
    --args "-skip -play=$PLAY" --settle $((FRAMES * 12 + 40)) --settle-pattern "ZZZ_NEVER_MATCHES" > "$OUT/launch_${name}.log" 2>&1 &
  L=$!
  until [ "$(stat -c %Y "$CK3_LOGS/debug.log" 2>/dev/null || echo 0)" -ge "$t0" ] && grep -aq "Setting idler 'In Game'" "$CK3_LOGS/debug.log" 2>/dev/null; do
    sleep 3; [ $(( $(date +%s) - t0 )) -gt 420 ] && { echo "$name: no In Game" >&2; break; }
  done
  echo "$name: In Game after $(( $(date +%s) - t0 )) s"
  F="$OUT/${name}_frames"; mkdir -p "$F"; sleep "$AFTER"
  for i in $(seq 1 "$FRAMES"); do
    ( cd "$F" && env -i PATH="$PATH" XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" WAYLAND_DISPLAY=ck3-headless weston-screenshooter >/dev/null 2>&1 ) || true
    sleep 12
  done
  last=$(ls -t "$F"/*.png 2>/dev/null | head -1)
  if [ -n "$last" ]; then cp "$last" "$OUT/${name}.png"; echo "$name: ${name}.png ($(ls "$F"/*.png | wc -l) frames)"; else echo "$name: screenshot failed"; fi
  grep -a "dnamodifier\|zrprobe\|fae_race\|ethnic" "$CK3_LOGS/error.log" 2>/dev/null | head -20 > "$OUT/${name}.errors.txt"
  wait $L
  cp -f "$BAK" "$DLC"; rm -f "$BAK" "$CK3_USER_DATA/mod/ck3_soak_probe.mod"
done
echo rc=0
