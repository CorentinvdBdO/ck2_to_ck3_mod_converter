"""Drainage-channel incision: put vanilla's valley network into the relief.

Measured gap (docs/step_map_heightmap.md section 2k, ``scripts/erosion_tune_crop.py``,
``scripts/measure_channel_depth.py``): at a fixed flow-accumulation cutoff our
Thay crop holds **0.34x** vanilla's channel share and a channel sits **~120
levels** below its 15 px neighbourhood where vanilla's sits **~250-360**.  No
erosion parameter moves it (incision x6, iterations x3, flatter diffusion,
a looser source bound: 0.27x-0.37x): the stream-power pass erodes *toward* a
graded profile and the synthesised seed has no network to follow.

So this pass states the network outright: route flow over the finished macro
surface (the same multiple-flow-direction relaxation the erosion uses), call
every pixel whose accumulation reaches ``acc_min`` a channel, and incise it by
``depth_levels`` scaled up the accumulation, softened by ``width_sigma_px``.
Run ``passes`` times so the second pass follows the concentration the first
one made.  It only ever lowers land, by at most ``depth_levels``, and the
caller's last step (the one-source-pixel bound) still clamps the result to the
CK2 author's own surface, so no pit the source does not allow can survive.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from .heightmap_erosion import _mfd_weights, flow_accumulation


def carve_channels(
    h: np.ndarray,
    land: np.ndarray,
    *,
    acc_iterations: int = 12,
    mfd_exponent: float = 4.0,
    acc_min: float = 40.0,
    depth_levels: float = 300.0,
    width_sigma_px: float = 1.0,
    passes: int = 2,
    gate: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, float]]:
    """Return ``(h_carved, stats)``; ``gate`` (bool) limits where it may cut."""
    out = h.astype(np.float32, copy=True)
    allow = land if gate is None else (land & gate)
    carved_px = 0
    mean_cut = 0.0
    for _ in range(max(0, passes)):
        weights = _mfd_weights(out, mfd_exponent)
        acc = flow_accumulation(weights, land, acc_iterations)
        del weights
        chan = allow & (acc >= acc_min)
        s = np.clip(np.log2(np.maximum(acc, acc_min) / acc_min) / 3.0, 0.4, 1.0)
        s *= chan
        gain = width_sigma_px * np.sqrt(2.0 * np.pi)
        cut = np.clip(gaussian_filter(s, width_sigma_px) * gain, 0.0, 1.0) * depth_levels
        cut *= allow
        out -= cut
        carved_px = int((cut > 1.0).sum())
        mean_cut = float(cut[cut > 1.0].mean()) if carved_px else 0.0
        del acc, chan, s, cut
    return out, {"carved_px": float(carved_px), "mean_cut_levels": round(mean_cut, 1)}
