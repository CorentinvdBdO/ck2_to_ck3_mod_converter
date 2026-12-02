#!/usr/bin/env bash
# One non-map regen + every check + the headless game test (+ optional soak), all under ONE
# CK3 lock so no other lane rewrites the output or launches the game in between.
#   scripts/regen_nonmap_and_test.sh [--soak SECS] [--errlog DEST]
# Pass condition for the game test: canary fired and no other failure (see below).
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
# MOD_NAME: a mod dir under claudespace/mods other than the shared one (a lane that must not touch a dir another lane
# has checked out on its own branch builds into its own git worktree of the mod repo).
export MOD_NAME="${MOD_NAME:-faerun_ck2_to_ck3_converted}"
export STEPS=descriptor,tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,races,characters,loc,decisions,events,on_actions,holy_orders,economy,tests
exec flock /tmp/claude-1000/ck3.lock bash -c '
  set -x
  MOD="$CS/mods/$MOD_NAME"
  uv run scripts/clean_step_outputs.py --config "$CFG" --out "$MOD" --steps "$STEPS" || exit 1
  rm -f "$MOD/localization/english/fae_titles_l_english.yml"   # stale, no step writes it
  uv run ck2ck3 --config "$CFG" --out "$MOD" --steps "$STEPS" || exit 1
  bad=0
  for s in check_economy_121 check_religion_doctrines check_governments; do
    extra=""; [ "$s" = check_economy_121 ] && extra="$MOD"   # it reads a mod dir: the one we just built
    o=$(uv run python -W ignore scripts/$s.py $extra 2>&1); echo "$o" | tail -3
    echo "$o" | grep -q "^MISSES: 0$" || { echo "FAIL $s"; bad=1; }
  done
  uv run scripts/check_ck3_loc.py "$MOD" || bad=1
  uv run scripts/build_loc_key_map.py --check || bad=1
  # PASS = the canary fired AND it is the only failure. ck3_test.sh exits 0 only then (6 = canary
  # silent, tests never ran; 5 = another test failed); the grep guards against an old runner that
  # reports "0 failures" without the gate (builds 22-27 passed that way, docs/ck3_test_framework.md 8.2).
  tlog=$(mktemp); "$CS/scripts/ck3_test.sh" "$MOD_NAME" --headless --no-vanilla-tests 2>&1 | tee "$tlog"
  rc=${PIPESTATUS[0]}
  if [ "$rc" -eq 0 ] && ! grep -q "^canary    fired.* 0 failure(s) besides it" "$tlog"; then
    echo "FAIL: runner exit 0 without a fired canary and zero other failures"; rc=6
  fi
  rm -f "$tlog"
  [ -n "$DEST" ] && cp "$ERRLOG" "$DEST"
  if [ "$SOAK" -gt 0 ] && [ "$rc" -eq 0 ]; then
    "$CS/scripts/ck3_soak.sh" "$MOD_NAME" --secs "$SOAK"; echo "soak rc=$?"
  fi
  [ "$bad" -eq 0 ] || exit 1
  exit $rc
'
