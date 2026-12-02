#!/usr/bin/env bash
# One non-map regen + every check + the headless game test (+ optional soak), all under ONE
# CK3 lock so no other lane rewrites the output or launches the game in between.
#   scripts/regen_nonmap_and_test.sh [--soak SECS] [--errlog DEST]
# Run under nohup with a log in docs/evidence/. Replaces regen_and_test_121.sh and
# regen_economy_121.sh. Exit: first failing stage's code (the soak and game test are reported).
set -uo pipefail
cd "$(dirname "$0")/.."
SOAK=0; DEST=""
while [ $# -gt 0 ]; do case "$1" in
  --soak) SOAK="$2"; shift 2 ;; --errlog) DEST="$2"; shift 2 ;; *) echo "bad arg $1" >&2; exit 2 ;; esac; done
CS=""
for d in .. ../.. ../../..; do [ -x "$d/claudespace/scripts/ck3_test.sh" ] && { CS="$(cd "$d/claudespace" && pwd)"; break; }; done
[ -n "$CS" ] || { echo "claudespace not found" >&2; exit 2; }
export CS SOAK DEST
export ERRLOG="$HOME/.local/share/Steam/steamapps/compatdata/1158310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Crusader Kings III/logs/error.log"
export CFG=addons/faerun/config.toml
export STEPS=descriptor,tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,characters,loc,decisions,events,on_actions,holy_orders,economy,tests
exec flock /tmp/claude-1000/ck3.lock bash -c '
  set -x
  MOD="$CS/mods/faerun_ck2_to_ck3_converted"
  uv run scripts/clean_step_outputs.py --config "$CFG" --steps "$STEPS" || exit 1
  rm -f "$MOD/localization/english/fae_titles_l_english.yml"   # stale, no step writes it
  uv run ck2ck3 --config "$CFG" --steps "$STEPS" || exit 1
  bad=0
  for s in check_economy_121 check_religion_doctrines check_governments; do
    o=$(uv run python -W ignore scripts/$s.py 2>&1); echo "$o" | tail -3
    echo "$o" | grep -q "^MISSES: 0$" || { echo "FAIL $s"; bad=1; }
  done
  uv run scripts/check_ck3_loc.py "$MOD" || bad=1
  uv run scripts/build_loc_key_map.py --check || bad=1
  "$CS/scripts/ck3_test.sh" faerun_ck2_to_ck3_converted --headless --no-vanilla-tests
  rc=$?
  [ -n "$DEST" ] && cp "$ERRLOG" "$DEST"
  if [ "$SOAK" -gt 0 ] && [ "$rc" -eq 0 ]; then
    "$CS/scripts/ck3_soak.sh" faerun_ck2_to_ck3_converted --secs "$SOAK"; echo "soak rc=$?"
  fi
  [ "$bad" -eq 0 ] || exit 1
  exit $rc
'
