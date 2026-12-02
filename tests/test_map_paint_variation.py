"""Spatial variation of the paint mix inside a class interior
(lane `terrain-fidelity-121`, docs/step_map_paint.md section 11)."""

from __future__ import annotations

import numpy as np

from ck2ck3.map import paint_edges, paint_variation as pv

ORD = {"plains_01": 10, "plains_01_noisy": 11, "plains_01_rough": 12,
       "v_a": 13, "v_b": 14, "v_c": 15, "hills_01": 16, "hills_01_rocks": 17,
       "hills_01_rocks_medi": 18, "v_h": 19}
MIX = {
    "plains": [("plains_01", 0.55), ("plains_01_noisy", 0.28), ("plains_01_rough", 0.17)],
    "hills": [("hills_01", 0.55), ("hills_01_rocks", 0.28), ("hills_01_rocks_medi", 0.17)],
}
VARIANTS = {"plains": ["v_a", "v_b", "v_c", "plains_01_noisy"], "hills": ["v_h"]}


def _codes(h=96, w=96):
    c = np.zeros((h, w), np.uint8)
    c[:, w // 2:] = 1
    return c, ["plains", "hills"]


def test_level_field_is_seeded_balanced_and_patchy():
    a = pv.level_field((200, 220), 12, 4, seed=5)
    b = pv.level_field((200, 220), 12, 4, seed=5)
    assert a.shape == (200, 220) and a.dtype == np.uint8
    assert (a == b).all()
    shares = np.bincount(a.ravel(), minlength=4) / a.size
    assert shares.min() > 0.15  # equal-probability levels
    # patches, not salt and pepper: neighbours mostly agree
    assert (a[:, 1:] == a[:, :-1]).mean() > 0.85
    assert not (a == pv.level_field((200, 220), 12, 4, seed=6)).all()


def test_read_variants_skips_comments(tmp_path):
    p = tmp_path / "v.csv"
    p.write_text("# c\nck3_terrain,material,x\nplains,v_a,1\nplains,v_b,2\nhills,v_h,3\n")
    assert pv.read_variants(p) == {"plains": ["v_a", "v_b"], "hills": ["v_h"]}
    assert pv.read_variants(tmp_path / "missing.csv") == {}


def _blend(variation):
    codes, names = _codes()
    land = np.ones(codes.shape, bool)
    land[:10] = False
    return paint_edges.build_soft_blend(
        codes, names, material_mix=MIX, ordinals=ORD, quantize=16, sigma_px=1.5,
        land_mask=land, variants=VARIANTS if variation else None,
        variation=pv.VariationSpec(patch_a_px=8, patch_b_px=10, patch_c_px=5) if variation else None,
    )


def test_variation_keeps_the_runtime_contract_and_adds_materials():
    base, var = _blend(False), _blend(True)
    assert (var.intensity.astype(int).sum(axis=2) == 255).all()
    # never an effect-layer ordinal, never a repeated live ordinal in a pixel
    live = var.intensity > 0
    assert (var.index[live] > 5).all()
    for p in range(0, var.index.shape[0], 7):
        for q in range(0, var.index.shape[1], 7):
            o = var.index[p, q][live[p, q]]
            assert len(set(o.tolist())) == len(o)
    nb = len(np.unique(base.index[10:, :48].reshape(-1, 4), axis=0))
    nv = len(np.unique(var.index[10:, :48].reshape(-1, 4), axis=0))
    assert nv > nb  # the plains interior is no longer one constant quadruple
    # the class map and edges are untouched
    assert (var.class_index == base.class_index).all()
    assert abs(var.stats["mean_primary_weight"] - base.stats["mean_primary_weight"]) < 0.08


def test_variation_is_deterministic_and_water_stays_constant():
    a, b = _blend(True), _blend(True)
    assert (a.index == b.index).all() and (a.intensity == b.intensity).all()
    water = a.index[:8, :30].reshape(-1, 4), a.intensity[:8, :30].reshape(-1, 4)
    assert len(np.unique(np.concatenate(water, 1), axis=0)) == 1


def test_variant_pool_never_repeats_a_base_material():
    mo = np.array([[10, 11, 12, 0]], np.uint8)
    mw = np.array([[0.55, 0.28, 0.17, 0.0]], np.float32)
    t_o, t_w = pv.class_tables(mo, mw, [[13, 14, 11]], pv.VariationSpec())
    assert np.allclose(t_w.sum(-1), 1.0, atol=1e-5)
    # a pool entry already in the base is never the swapped tertiary twice
    for a in range(pv.LEVELS_A):
        for cc in range(pv.LEVELS_C):
            row = t_o[0, a, 2, cc][t_w[0, a, 2, cc] > 0]
            assert len(set(row.tolist())) == len(row)
