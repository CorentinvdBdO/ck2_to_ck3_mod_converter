#!/usr/bin/env bash
# Non-map regen into the converted mod, then the in-game scripted tests, both under the shared
# CK3 lock so no other lane rewrites the output between them.
#   scripts/regen_nonmap_and_test.sh [error-log-copy-dest]
# The error.log is copied out inside the lock: the next launch (any lane) overwrites it.
set -uo pipefail
cd "$(dirname "$0")/.."
export CS="$(cd ../../../claudespace && pwd)"
export DEST="${1:-}"
export ERRLOG="$HOME/.local/share/Steam/steamapps/compatdata/1158310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Crusader Kings III/logs/error.log"
STEPS="tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,characters,loc,decisions,events,on_actions,holy_orders,tests"
flock /tmp/claude-1000/ck3.lock bash -c '
  rm -f "$CS/mods/faerun_ck2_to_ck3_converted/localization/english/fae_titles_l_english.yml"
  uv run ck2ck3 --config addons/faerun/config.toml --steps '"$STEPS"' || exit 1
  "$CS/scripts/ck3_test.sh" faerun_ck2_to_ck3_converted --headless --no-vanilla-tests
  rc=$?
  [ -n "$DEST" ] && cp "$ERRLOG" "$DEST"
  exit $rc
'
