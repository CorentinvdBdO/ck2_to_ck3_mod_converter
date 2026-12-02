"""Soften the material patch edges of a finished ``detail_index``/``detail_intensity`` pair.

Why (lane ``terrain-fidelity-2``, ``docs/step_map_paint.md`` section 13): the engine
samples ``detail_index`` NEAREST and ``detail_intensity`` bilinear, so wherever slot k's
ordinal changes between two texels while slot k still carries weight, the surface shows a
one-texel colour jump.  The class-interior variation and the relief-family substitution
put whole patches of contrasting materials (olive grass, ochre soil, blue-white scree
snow) side by side with exactly that kind of edge, and at close zoom every patch is an
axis-aligned staircase.  The jump size is ``min(w_a, w_b) * |colour(a) - colour(b)|``.

The fix works on the *mixture*, not on the slots: every texel is a sparse
material -> weight vector (its four live slots); each material's weight field is
Gaussian-blurred, and each texel keeps its four heaviest materials, rescaled to the
original total and re-quantised.  After that the weight of a material falls to ~0 across
``~2 sigma`` texels before any slot can change its ordinal for it, so the discontinuity
is a ramp.  Interiors of a patch stay constant (RLE-friendly); only the edges gain
distinct values.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

TOTAL = 255


def _quantize(w: np.ndarray, q: int) -> np.ndarray:
    """Round float weights ``(4, h, w)`` to multiples of ``q`` summing to ``TOTAL``."""
    if q <= 1:
        out = np.rint(w).astype(np.int16)
    else:
        out = (np.rint(w / q) * q).astype(np.int16)
    # fix the residual on the heaviest slot (slot 0 after the sort)
    out[0] += TOTAL - out.sum(axis=0, dtype=np.int16)
    return np.clip(out, 0, TOTAL)


def soften_tile(
    index: np.ndarray, intensity: np.ndarray, sigma: float, quantize: int
) -> tuple[np.ndarray, np.ndarray]:
    """``(h, w, 4)`` uint8 pair -> softened pair (same shapes)."""
    h, w = index.shape[:2]
    wt = intensity.astype(np.float32)
    total = wt.sum(axis=-1)
    mats = np.unique(index[wt > 0])
    if mats.size <= 1:
        return index, intensity
    field = np.zeros((mats.size, h, w), np.float32)
    lut = np.zeros(256, np.int16)
    lut[mats] = np.arange(mats.size)
    for k in range(4):
        sel = lut[index[..., k]]
        np.add.at(field, (sel, *np.indices((h, w))), wt[..., k])
    for m in range(mats.size):
        field[m] = gaussian_filter(field[m], sigma, mode="nearest")
    n = min(4, mats.size)
    order = np.argsort(-field, axis=0)[:n]
    vals = np.take_along_axis(field, order, axis=0)
    if n < 4:
        vals = np.concatenate([vals, np.zeros((4 - n, h, w), np.float32)])
        order = np.concatenate([order, np.zeros((4 - n, h, w), order.dtype)])
    tot_blur = field.sum(axis=0)
    scale = np.where(vals.sum(axis=0) > 0, tot_blur / np.maximum(vals.sum(axis=0), 1e-6), 0.0)
    vals = vals * scale * (TOTAL / np.maximum(tot_blur, 1e-6))
    q = _quantize(vals, quantize)
    new_index = mats[order].astype(np.uint8)
    # a dead slot repeats the texel's own primary (never ordinal 0)
    dead = q <= 0
    primary = new_index[0]
    for k in range(1, 4):
        new_index[k] = np.where(dead[k], primary, new_index[k])
    out_i = np.moveaxis(new_index, 0, -1)
    out_w = np.moveaxis(q.astype(np.uint8), 0, -1)
    # texels that carried no weight at all (water / padding) are left untouched
    keep = total <= 0
    if keep.any():
        out_i = np.where(keep[..., None], index, out_i)
        out_w = np.where(keep[..., None], intensity, out_w)
    return np.ascontiguousarray(out_i), np.ascontiguousarray(out_w)


def soften(
    index: np.ndarray,
    intensity: np.ndarray,
    *,
    sigma: float = 2.0,
    quantize: int = 16,
    tile: int = 512,
    log=None,
) -> tuple[np.ndarray, np.ndarray]:
    """Whole-canvas :func:`soften_tile` in tiles with a ``4 sigma`` halo."""
    h, w = index.shape[:2]
    halo = int(np.ceil(4 * sigma)) + 1
    out_i = np.empty_like(index)
    out_w = np.empty_like(intensity)
    for y0 in range(0, h, tile):
        for x0 in range(0, w, tile):
            y1, x1 = min(h, y0 + tile), min(w, x0 + tile)
            ya, xa = max(0, y0 - halo), max(0, x0 - halo)
            yb, xb = min(h, y1 + halo), min(w, x1 + halo)
            ti, tw = soften_tile(index[ya:yb, xa:xb], intensity[ya:yb, xa:xb], sigma, quantize)
            out_i[y0:y1, x0:x1] = ti[y0 - ya : y1 - ya, x0 - xa : x1 - xa]
            out_w[y0:y1, x0:x1] = tw[y0 - ya : y1 - ya, x0 - xa : x1 - xa]
        if log:
            log(f"paint soften: rows {y1}/{h}")
    return out_i, out_w
