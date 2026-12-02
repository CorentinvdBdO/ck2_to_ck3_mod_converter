#!/usr/bin/env python3
"""Delete (or list) the output paths owned by the given steps, so a regen of those steps
leaves no file that no step writes any more.

    uv run scripts/clean_step_outputs.py --config addons/faerun/config.toml --steps a,b [--out DIR] [--list]

Only paths in each step's ``OUTPUTS`` are touched; ``map`` and ``clean`` are refused.
"""
from __future__ import annotations

import argparse
import shutil
import tomllib
from pathlib import Path

from ck2ck3 import steps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--steps", required=True)
    ap.add_argument("--out", help="output mod dir (default: [paths] out of the config)")
    ap.add_argument("--list", action="store_true", help="only list what exists")
    a = ap.parse_args()
    cfg = tomllib.loads(Path(a.config).read_text(encoding="utf-8"))
    out = Path(a.out or cfg["paths"]["out"])
    prefix = cfg.get("mod", {}).get("prefix", cfg.get("prefix", "fae"))
    n = 0
    for name in a.steps.split(","):
        if name in ("map", "clean"):
            raise SystemExit(f"refusing step {name!r}")
        for rel in steps.owned_outputs(steps.load(name), prefix):
            p = out / rel
            if not (p.exists() or p.is_symlink()):
                continue
            n += 1
            print(("exists " if a.list else "remove ") + rel)
            if not a.list:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    print(f"{n} paths")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
