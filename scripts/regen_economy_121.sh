#!/usr/bin/env bash
# Regenerate everything except `map`/`clean` into the claudespace mod, validate the
# economy ids, and run the in-game tests, all under the one CK3 lock so no other lane
# rewrites the output between them (three lanes share that directory).
# Usage: nohup scripts/regen_economy_121.sh > docs/evidence/economy_districts_121_run.log 2>&1 &
set -uo pipefail
cd "$(dirname "$0")/.."
STEPS=descriptor,tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,characters,loc,decisions,events,on_actions,holy_orders,economy,tests
exec flock /tmp/claude-1000/ck3.lock bash -c "
  set -x
  uv run ck2ck3 --config addons/faerun/config.toml --steps $STEPS || exit 1
  uv run python -W ignore scripts/check_economy_121.py || exit 1
  $(ls ../claudespace/scripts/ck3_test.sh ../../../claudespace/scripts/ck3_test.sh 2>/dev/null | head -1) faerun_ck2_to_ck3_converted --headless --no-vanilla-tests
"
