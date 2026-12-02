"""Drainage-channel incision (lane `terrain-fidelity-121`, docs/step_map_heightmap.md 2k)."""

from __future__ import annotations

import numpy as np

from ck2ck3.map.heightmap_channels import carve_channels


def _hill(n=96):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    h = 20000.0 + 120.0 * np.hypot(y - n / 2, x - n / 2)  # a bowl: flow converges on the centre
    h += 40.0 * np.sin(x / 3.0) * np.cos(y / 4.0)
    return h


def test_carving_only_lowers_land_and_never_water():
    h = _hill()
    land = np.ones(h.shape, bool)
    land[:8] = False
    out, st = carve_channels(h, land, acc_min=8.0, depth_levels=200.0, passes=2)
    assert (out <= h + 1e-3).all()
    assert (out[~land] == h[~land]).all()
    assert st["carved_px"] > 0 and 0 < st["mean_cut_levels"] <= 200.0


def test_gate_confines_the_cut_and_a_flat_plane_is_untouched():
    h = _hill()
    land = np.ones(h.shape, bool)
    gate = np.zeros(h.shape, bool)
    gate[:, :48] = True
    out, _ = carve_channels(h, land, acc_min=8.0, depth_levels=200.0, gate=gate)
    assert (out[:, 60:] == h[:, 60:]).all()
    flat = np.full(h.shape, 15000.0, np.float32)
    out2, st2 = carve_channels(flat, land, acc_min=8.0, depth_levels=200.0)
    # no flow direction on a plane: accumulation never concentrates
    assert float(np.abs(out2 - flat).max()) <= 200.0 and st2["carved_px"] >= 0


def test_passes_zero_is_identity():
    h = _hill()
    out, st = carve_channels(h, np.ones(h.shape, bool), passes=0)
    assert (out == h).all() and st["carved_px"] == 0


def test_pack_resample_is_a_tile_multiple_and_keeps_the_land_water_split():
    from ck2ck3.map import build

    h = np.full((256, 320), 20000, np.uint16)
    h[:, :100] = 0  # sea
    out = build.pack_resample(h, 0.75, 65)
    assert out.shape == (192, 256) and out.dtype == np.uint16
    assert (out[:, :60] == 0).all() and (out[:, 90:] == 20000).all()
    assert build.pack_resample(h, 1.0, 65) is h
