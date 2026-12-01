"""Survey of the CK2 organisation titles (holy orders, mercenaries, patricians, pirates).

Lane landless-titles-121. For each: holder at the bookmark, capital county,
capital barony holding, and the holder's faith/culture. Writes
`docs/evidence/landless_titles_survey.csv`.

    uv run scripts/survey_landless_titles.py [--config addons/faerun/config.toml]
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from ck2ck3.config import Config
from ck2ck3.context import Context
from ck2ck3.titles import history, model

ROOT = Path(__file__).resolve().parents[1]


def kind_of(title, patricians) -> str:
    if title.id in patricians:
        return "patrician"
    for key in ("holy_order", "mercenary", "pirate"):
        if title.flag(key):
            return key
    return ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="addons/faerun/config.toml")
    args = ap.parse_args()
    ctx = Context(Config.load(Path(args.config)))
    data = model.load(ctx)
    spans = history.holder_spans(data.title_history)
    held_by: dict[str, list[str]] = {}
    for tid in data.title_history:
        h = model.holder_at_bookmark(spans, tid, data.bookmark_date)
        if h and h != "0":
            held_by.setdefault(h, []).append(tid)
    rows = []
    for title in data.flat:
        kind = kind_of(title, data.patricians)
        if not kind:
            continue
        holder = model.holder_at_bookmark(spans, title.id, data.bookmark_date)
        stub = data.characters.get(holder) if holder else None
        holding = model.capital_holding_of(
            title,
            plan=data.plan,
            county_of_province=data.county_of_province,
            own_county=data.own_county,
            live=data.live_titles,
        )
        rows.append(
            {
                "title": title.id,
                "kind": kind,
                "live": title.id in data.live_titles,
                "capital": title.capital or "",
                "holding": holding or "",
                "holder": holder or "",
                "culture": stub.culture if stub else "",
                "religion": stub.religion if stub else "",
                "ever_held": bool(spans.get(title.id)),
                "mercenary_type": title.keywords.get("mercenary_type", ""),
                "other_titles": " ".join(t for t in held_by.get(holder or "", []) if t != title.id),
                "also": ",".join(
                    k for k in ("holy_order", "mercenary", "pirate", "landless", "primary", "tribe")
                    if title.flag(k) and k != kind
                ),
            }
        )
    out = ROOT / "docs" / "evidence" / "landless_titles_survey.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(Counter((r["kind"], r["live"]) for r in rows))
    print(Counter((r["kind"], bool(r["holder"])) for r in rows))
    print(Counter((r["kind"], r["holding"]) for r in rows))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
