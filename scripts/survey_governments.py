"""Survey of how CK2 governments land on Faerun titles (lane governments-121).

Builds the title model and tallies, per title tier, the derived CK3 government
against the holding type of the title's capital county's capital barony and the
raw CK2 signals (explicit `government =`, title flags). Writes
`docs/evidence/governments_survey.csv` and prints a summary.

    uv run scripts/survey_governments.py [--config configs/faerun.toml]
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from ck2ck3.config import Config
from ck2ck3.context import Context
from ck2ck3.titles import model, place

ROOT = Path(__file__).resolve().parents[1]
TIER = {"b": "barony", "c": "county", "d": "duchy", "k": "kingdom", "e": "empire"}


def capital_holding(data, title) -> tuple[str, str]:
    """(capital county, CK2 holding of its capital barony) for a title."""
    county = None
    if title.prefix == "c":
        county = title.id
    elif title.prefix == "b":
        county = title.parent
    else:
        county = data.own_county.get(title.id)
        if title.capital:
            try:
                cand = data.county_of_province.get(int(title.capital))
            except ValueError:
                cand = None
            if cand in data.live_titles:
                county = cand
    if not county:
        return "", ""
    baronies = data.plan.by_county.get(county) or []
    if not baronies:
        return county, ""
    placement = data.plan.by_barony.get(baronies[0])
    return county, (placement.holding or "") if placement else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="addons/faerun/config.toml")
    args = ap.parse_args()
    cfg = Config.load(Path(args.config))
    ctx = Context(cfg)
    data = model.load(ctx)
    rows = []
    tally: Counter = Counter()
    for title in data.flat:
        if title.id not in data.live_titles:
            continue
        county, holding = capital_holding(data, title)
        choice = data.government[title.id]
        row = {
            "title": title.id,
            "tier": TIER[title.prefix],
            "ck3_government": choice.government,
            "reason": choice.reason,
            "capital_county": county,
            "capital_holding": holding,
        }
        rows.append(row)
        tally[(row["tier"], choice.government, holding)] += 1
    out = ROOT / "docs" / "evidence" / "governments_survey.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for key, n in sorted(tally.items()):
        print(n, *key)


if __name__ == "__main__":
    main()
