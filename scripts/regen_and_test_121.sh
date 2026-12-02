#!/usr/bin/env bash
# Non-map regen into the claudespace mod, then the headless game test, in ONE flock
# so a sibling lane cannot overwrite the shared output dir in between.
# Usage: scripts/regen_and_test_121.sh [config]    (run under nohup, log in docs/evidence/)
set -euo pipefail
cd "$(dirname "$0")/.."
config="${1:-addons/faerun/config.toml}"
CS=""
for d in .. ../.. ../../..; do [ -x "$d/claudespace/scripts/ck3_test.sh" ] && { CS="$(cd "$d/claudespace" && pwd)"; break; }; done
[ -n "$CS" ] || { echo "claudespace not found" >&2; exit 2; }
exec flock /tmp/claude-1000/ck3.lock bash -c '
  uv run ck2ck3 --config "'"$config"'" --steps descriptor,tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,characters,loc,decisions,events,holy_orders,on_actions,tests &&
  '"$CS"'/scripts/ck3_test.sh faerun_ck2_to_ck3_converted --headless --no-vanilla-tests'
