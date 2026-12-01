#!/usr/bin/env bash
# Every default step except `map`, in DEFAULT_ORDER, into a scratch dir.
# Needs build/<prefix>/state/ from one earlier `--steps map` run.
# Usage: scripts/run_nonmap_steps.sh <out dir> [config]   (default addons/faerun/config.toml)
set -euo pipefail
out="${1:?usage: run_nonmap_steps.sh <out dir> [config]}"
config="${2:-addons/faerun/config.toml}"
exec uv run ck2ck3 --config "$config" --out "$out" --no-evidence --steps \
  clean,descriptor,tc_template,dynasties,cultures,religions,titles,history_titles,bookmarks,traits,characters,loc,decisions,events,on_actions,tests
