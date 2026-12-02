"""Sanity-check a generated common/landed_titles tree: duplicate ids, tier nesting, capital targets.

Usage: uv run scripts/check_title_tree.py <mod dir>
Exit 1 on any finding. Brace-depth scan, no full parse (fast, and independent of ck2ck3.pdx).
"""
import re
import sys
from collections import Counter
from pathlib import Path

TIER = {"b": 0, "c": 1, "d": 2, "k": 3, "e": 4, "h": 5}
TITLE = re.compile(r"^\s*([bcdkeh]_[A-Za-z0-9_'\-]+)\s*=\s*\{")


def main(mod: Path) -> int:
    seen: Counter = Counter()
    bad = []
    caps: list[tuple[str, str]] = []
    for f in sorted((mod / "common/landed_titles").rglob("*.txt")):
        stack: list[tuple[str, int]] = []  # (title, depth at which it opened)
        depth = 0
        for ln, raw in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = raw.split("#", 1)[0]
            m = TITLE.match(line)
            if m:
                t = m.group(1)
                seen[t] += 1
                if stack and TIER[t[0]] >= TIER[stack[-1][0][0]]:
                    bad.append(f"{f.name}:{ln} {t} nested in {stack[-1][0]}")
                stack.append((t, depth))
            cm = re.match(r"^\s*capital\s*=\s*([a-z]_\S+)", line)
            if cm and stack:
                caps.append((stack[-1][0], cm.group(1)))
            depth += line.count("{") - line.count("}")
            while stack and depth <= stack[-1][1]:
                stack.pop()
    dups = [t for t, n in seen.items() if n > 1]
    for t in dups[:20]:
        bad.append(f"duplicate definition {t} x{seen[t]}")
    for t, c in caps:
        if c not in seen:
            bad.append(f"{t} capital {c} undefined")
    print(f"titles {len(seen)}, duplicates {len(dups)}, capitals {len(caps)}, findings {len(bad)}")
    for b in bad[:40]:
        print(" ", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
