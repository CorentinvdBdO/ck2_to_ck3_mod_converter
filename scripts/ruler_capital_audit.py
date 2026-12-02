#!/usr/bin/env python3
"""Which rulers fail the generated test `fae_map_every_ruler_holds_its_capital`, and why.

Replays the test statically from a generated mod's files: a *ruler* holds a county-or-higher title at
the start date (alive, holder != 0); its capital county is the de-jure capital chain of its
primary (highest-tier) title; it passes when it personally holds that county's capital barony.
Mirrors vanilla `tests/history_capitals.txt`. Validated against the game: the diagnostic run of
2026-12-02 counted 116 failing playable rulers on build 28, and `error.log` names characters
8447 (d_deep_realm) and 10757 (d_plains_of_purple_dust) as having no capital.

    uv run scripts/ruler_capital_audit.py <mod dir> [--date 1357.1.1] [--csv OUT]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from ck2ck3 import pdx  # noqa: E402

TIERS = {"b": 0, "c": 1, "d": 2, "k": 3, "e": 4, "h": 5}
TITLE_RE = re.compile(r"^([bcdkeh])_")
DATE_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def date_key(s: str) -> tuple[int, int, int]:
    m = DATE_RE.match(s)
    return (int(m[1]), int(m[2]), int(m[3])) if m else (10**9, 0, 0)


def parse(path: Path) -> pdx.Document:
    return pdx.parse(pdx.read_text(path)[0])


def read_titles(mod: Path):
    """tier, parent, capital (title id) and de-jure children per title id."""
    info: dict[str, dict] = {}

    def walk(block, parent):
        for n in block.nodes():
            if TITLE_RE.match(n.key):
                d = {"parent": parent, "capital": None, "children": [], "province": None}
                info[n.key] = d
                cap = n.block.get("capital")
                d["capital"] = str(cap) if cap else None
                d["province"] = n.block.get("province")
                if parent:
                    info[parent]["children"].append(n.key)
                walk(n.block, n.key)

    for f in sorted((mod / "common/landed_titles").glob("*.txt")):
        walk(parse(f), None)
    return info


def read_holders(mod: Path, when: tuple[int, int, int]) -> dict[str, str]:
    holders: dict[str, str] = {}
    for f in sorted((mod / "history/titles").glob("*.txt")):
        for n in parse(f).nodes():
            if not TITLE_RE.match(n.key):
                continue
            h = None
            for d in sorted((x for x in n.block.nodes() if DATE_RE.match(x.key)), key=lambda x: date_key(x.key)):
                if date_key(d.key) > when:
                    break
                v = d.block.get("holder")
                if v is not None:
                    h = str(v)
            if h not in (None, "0"):
                holders[n.key] = h
    return holders


def read_alive(mod: Path, when: tuple[int, int, int]) -> dict[str, int]:
    """Alive characters at ``when`` mapped to their age in years."""
    alive: dict[str, int] = {}
    for f in sorted((mod / "history/characters").glob("*.txt")):
        for n in parse(f).nodes():
            born = died = None
            for d in n.block.nodes():
                if not DATE_RE.match(d.key):
                    continue
                if d.block.get("birth") is not None and born is None:
                    born = date_key(d.key)
                if d.block.get("death") is not None and died is None:
                    died = date_key(d.key)
            if born is not None and born <= when and (died is None or died > when):
                alive[n.key] = when[0] - born[0]
    return alive


def capital_county(title: str, info: dict) -> str | None:
    """De-jure capital chain down to a county; None when it ends without one."""
    seen = set()
    while title and title not in seen:
        seen.add(title)
        tier = TIERS[title[0]]
        if tier <= 1:
            return title if tier == 1 else None
        title = info[title]["capital"]
        if title and title not in info:
            return None
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mod", type=Path)
    ap.add_argument("--date", default="1357.1.1")
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args()
    when = date_key(a.date)
    info = read_titles(a.mod)
    holders = read_holders(a.mod, when)
    alive = read_alive(a.mod, when)
    held: dict[str, list[str]] = {}
    for t, h in holders.items():
        held.setdefault(h, []).append(t)
    rows = []
    for ch, ts in sorted(held.items()):
        landed = [t for t in ts if TIERS[t[0]] >= 1]
        if not landed:
            continue
        top = max(TIERS[t[0]] for t in landed)
        primaries = [t for t in landed if TIERS[t[0]] == top]
        verdicts = []
        for p in primaries:
            cc = capital_county(p, info)
            if cc is None:
                verdicts.append((p, "no capital county", "", ""))
                continue
            cap_b = info[cc]["capital"]
            if cap_b is None or cap_b not in info or TIERS[cap_b[0]] != 0:
                # CK3 default: the county's first barony (a `capital = c_self` line is ignored)
                cap_b = next((c for c in info[cc]["children"] if TIERS[c[0]] == 0), None)
            if cap_b is None or cap_b not in info or TIERS[cap_b[0]] != 0:
                verdicts.append((p, "county has no capital barony", cc, str(cap_b)))
                continue
            ch_h = holders.get(cc)
            # a barony with no history line of its own is held by its county's holder (assumed engine default)
            bh = holders.get(cap_b) or ch_h
            if bh == ch:
                verdicts.append((p, "ok", cc, cap_b))
            elif bh is None:
                verdicts.append((p, "capital county unheld", cc, cap_b))
            else:
                verdicts.append((p, f"capital barony held by {bh}" + ("" if ch_h == ch else f" (county by {ch_h})"), cc, cap_b))
        # CK3 picks one primary title; report the best case so a pass is never overstated as a fail.
        ok = next((v for v in verdicts if v[1] == "ok"), None)
        v = ok or verdicts[0]
        if ok is None:
            # The engine falls back to a county the ruler holds (only 2 "has no capital" lines in the
            # build-28 error.log against ~200 de-jure capitals held by others): pass if any held
            # county's capital barony is the ruler's own.
            for t in ts:
                if TIERS[t[0]] != 1:
                    continue
                cb = next((c for c in info[t]["children"] if TIERS[c[0]] == 0), None)
                if info[t]["capital"] in info and TIERS[info[t]["capital"][0]] == 0:
                    cb = info[t]["capital"]
                if cb and (holders.get(cb) or holders.get(t)) == ch:
                    v = (v[0], "ok (fallback to held county %s)" % t, t, cb)
                    break
            else:
                if not any(TIERS[t[0]] == 1 for t in ts):
                    v = (v[0], "holds no county", v[2], v[3])
        rows.append({
            "character": ch, "alive": ch in alive and alive[ch] >= 16, "top_tier": "cdke"[top - 1] if top <= 4 else "h",
            "n_top_titles": len(primaries), "primary": v[0], "verdict": v[1], "capital_county": v[2], "capital_barony": v[3],
        })
    bad = [r for r in rows if not r["verdict"].startswith("ok")]
    live_bad = [r for r in bad if r["alive"]]
    print(f"rulers at {a.date}: {len(rows)} (alive and adult {sum(r['alive'] for r in rows)}); failing {len(bad)}, failing and alive {len(live_bad)}")
    print("by verdict (alive only):")
    for k, n in Counter(re.sub(r"held by \S+.*", "held by other", r["verdict"]) for r in live_bad).most_common():
        print(f"  {n:5d}  {k}")
    print("by top tier (alive failing):", dict(Counter(r["top_tier"] for r in live_bad)))
    for who in ("fae_17260", "fae_40106"):
        print(who, [r for r in rows if r["character"] == who])
    if a.csv:
        with a.csv.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(bad)
    return 0


if __name__ == "__main__":
    sys.exit(main())
