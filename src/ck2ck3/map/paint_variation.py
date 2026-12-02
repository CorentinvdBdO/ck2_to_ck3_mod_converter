"""Spatial variation of the terrain-paint mix inside a class interior.

Why (playtest 2026-12-02, "repeating patterns at close zoom"; measured in
``docs/step_map_paint.md`` section 12): after lane ``paint-edges`` a class
interior was ONE constant RGBA quadruple, so each material tiled uniformly over
hundreds of kilometres.  Vanilla's own paint is nothing like that: a random
24 km window holds a median 8 distinct materials and 254 distinct
(index, intensity) rows, ours held 16 rows (``scripts/measure_paint_variation.py``).

Three smooth, seeded, class-agnostic *level fields* are laid over the canvas
(level sets of low-pass noise, so the patches are organic blobs with constant
interiors -- they run-length compress, a per-pixel noise field would not):

* **A** picks which *variant material* replaces the class's tertiary slot;
* **B** tilts the primary weight by up to ``tilt`` (mean preserved);
* **C** adds a small *accent* material (``accent_weight``) in the fourth channel.

The variant pool per CK3 terrain key is ``mappings/terrain_paint_variants.csv``
(``scripts/build_paint_variants_csv.py``): vanilla's own same-family materials
and its generic regional base layers.  Class MAP and class edges are untouched,
so the macro invariant (a class never moves more than one CK2 source pixel) is
not touched either; only the material mix inside a class changes.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, zoom

LEVELS_A = 4
LEVELS_B = 5
LEVELS_C = 3


@dataclass(frozen=True)
class VariationSpec:
    patch_a_px: float = 16.0
    patch_b_px: float = 24.0
    patch_c_px: float = 8.0
    tilt: float = 0.20
    accent_weight: float = 0.08
    seed: int = 1357


def read_variants(path: str | Path) -> dict[str, list[str]]:
    """CK3 terrain key -> variant material names, in file order."""
    p = Path(path)
    if not p.exists():
        return {}
    with p.open("r", encoding="utf-8", newline="") as fh:
        lines = [ln for ln in fh if not ln.lstrip().startswith("#")]
    out: dict[str, list[str]] = {}
    for row in csv.DictReader(lines):
        key = (row.get("ck3_terrain") or "").strip()
        mat = (row.get("material") or "").strip()
        if key and mat:
            out.setdefault(key, []).append(mat)
    return out


def level_field(
    shape: tuple[int, int], patch_px: float, levels: int, seed: int, *, ds: int = 4
) -> np.ndarray:
    """uint8 HxW of equal-probability levels 0..levels-1, blobs ~``patch_px`` wide."""
    h, w = shape
    ch, cw = -(-h // ds), -(-w // ds)
    rng = np.random.default_rng(seed)
    coarse = gaussian_filter(
        rng.standard_normal((ch, cw), dtype=np.float32),
        max(0.5, patch_px / ds * 0.5),
        mode="wrap",
    )
    cuts = np.quantile(coarse, np.linspace(0, 1, levels + 1)[1:-1])
    fine = zoom(coarse, (h / ch, w / cw), order=1, mode="nearest")[:h, :w]
    if fine.shape != (h, w):  # zoom rounding
        pad = np.pad(fine, ((0, h - fine.shape[0]), (0, w - fine.shape[1])), mode="edge")
        fine = pad
    out = np.digitize(fine, cuts).astype(np.uint8)
    return out


def class_tables(
    mix_ord: np.ndarray,
    mix_w: np.ndarray,
    pools: list[list[int]],
    spec: VariationSpec,
) -> tuple[np.ndarray, np.ndarray]:
    """(ncls, A, B, C, 4) ordinal and weight tables from the base (ncls, 4) mix.

    ``pools[c]`` are the variant ordinals of class ``c`` (already free of the
    class's own base materials).  Weights come out descending-unsorted; the
    caller's top-4 selection sorts them.
    """
    n = mix_ord.shape[0]
    t_ord = np.zeros((n, LEVELS_A, LEVELS_B, LEVELS_C, 4), dtype=np.uint8)
    t_w = np.zeros((n, LEVELS_A, LEVELS_B, LEVELS_C, 4), dtype=np.float32)
    tilts = np.linspace(-spec.tilt, spec.tilt, LEVELS_B)
    for c in range(n):
        base_o = mix_ord[c].copy()
        base_w = mix_w[c].astype(np.float64)
        pool = [int(o) for o in pools[c] if int(o) not in {int(x) for x in base_o}]
        nlive = int((base_w > 0).sum())
        for a in range(LEVELS_A):
            o = base_o.copy()
            if a > 0 and pool and nlive >= 3:
                o[2] = pool[(a - 1) % len(pool)]
            for b in range(LEVELS_B):
                w = base_w.copy()
                if nlive >= 2:
                    w1 = float(np.clip(w[0] + tilts[b], 0.30, 0.80))
                    rest = 1.0 - w[0]
                    if rest > 1e-9:
                        w[1:] *= (1.0 - w1) / rest
                    w[0] = w1
                for cc in range(LEVELS_C):
                    oo, ww = o.copy(), w.copy()
                    if cc > 0 and pool:
                        acc = pool[(a + cc) % len(pool)]
                        if acc in oo[:nlive]:
                            acc = pool[(a + cc + 1) % len(pool)]
                        if acc not in oo[:nlive]:
                            slot = min(nlive, 3)
                            ww *= 1.0 - spec.accent_weight
                            oo[slot], ww[slot] = acc, spec.accent_weight
                    t_ord[c, a, b, cc] = oo
                    t_w[c, a, b, cc] = ww
    return t_ord, t_w
