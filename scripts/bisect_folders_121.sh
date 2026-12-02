#!/usr/bin/env bash
# Fast folder bisection of a load crash (ck3_bisect.sh waits the full launch timeout even when the
# game is already dead, ~5-10 min per folder). Here: 90 s per folder, restore on exit/interrupt.
# Usage: scripts/bisect_folders_121.sh <mod-name> <rel[,rel...]>...   ("" = control, nothing moved)
# A spec "path@replacement" swaps the path for a copy of replacement (restored afterwards).
# Output: one line per run: moved | idlers | crash dirs created | crash address
set -uo pipefail
CS="${CS:-$HOME/git/paradox/ck3/claudespace}"
. "$CS/scripts/ck3_paths.sh"
mod="$1"; shift; M="$CS/mods/$mod"; A="$(mktemp -d)"; cur=""
restore(){ local r; for r in ${cur//,/ }; do r="${r%%@*}"; [ -f "$A/${r//\//_}" ] && rm -f "$M/$r"; done;  for r in ${cur//,/ }; do r="${r%%@*}"; [ -e "$A/${r//\//_}" ] && mv "$A/${r//\//_}" "$M/$r"; done; cur=""; }
trap restore EXIT INT TERM
for rel in "$@"; do
  if [ -n "$rel" ]; then
    for r in ${rel//,/ }; do r="${r%%@*}"; [ -e "$M/$r" ] || { echo "$r | absent"; continue 2; }; done
    cur="$rel"
    for r in ${rel//,/ }; do t="${r%%@*}"; mv "$M/$t" "$A/${t//\//_}"; [ "$t" != "$r" ] && cp -r "${r#*@}" "$M/$t"; done
  fi
  stamp="$(mktemp)"
  (cd "$CS" && scripts/ck3_launch.sh "$mod" --headless --debug --timeout 90 --args "-test" --marker "Setting idler 'In Game'" >/dev/null 2>&1)
  idl=$(grep -o "Setting idler '[^']*'" "$CK3_LOGS/debug.log" | sed "s/Setting idler '//; s/'//" | uniq | paste -sd,)
  cr=$(find "$CK3_USER_DATA/crashes" -maxdepth 1 -newer "$stamp" -type d | tail -n +2 | wc -l)
  last=$(ls -t "$CK3_USER_DATA/crashes" | head -1)
  addr=$(grep -o "at address 0x[0-9A-F]*" "$CK3_USER_DATA/crashes/$last/exception.txt" 2>/dev/null)
  echo "${rel:-<control>} | ${idl:-none} | newer-crash-dirs=$cr | $addr"
  restore; rm -f "$stamp"
done
