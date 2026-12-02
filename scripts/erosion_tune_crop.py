#!/usr/bin/env python
"""Erosion fidelity on crops: run heightmap_detail.apply with config variants on
a Thay / Spine crop (scripts/heightmap_2x_crop.py inputs, 2x) and score each
against vanilla on drainage density, valley V/U ratio and gradient kurtosis.

Vanilla reference = the same three mountain windows as scripts/measure_relief_shape.py
(drainage cutoff = vanilla pooled 98th percentile of flow accumulation).

  uv run python scripts/erosion_tune_crop.py --region thay [--variant a b] [--csv out.csv]
Variants are defined below (HeightmapDetailConfig overrides on the shipped config).
"""
import argparse, csv, sys, time
from dataclasses import replace
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(Path(__file__).parent))
import heightmap_2x_crop as H2
import measure_relief_shape as M
import relief_pits_common as P
from thay_render import REGIONS
from ck2ck3.map import heightmap_detail as hd

VARIANTS = {
    "shipped": {},
    "iter32": dict(erosion_iterations=32),
    "accum8": dict(erosion_accum_iterations=8),
    "accum8_iter32": dict(erosion_accum_iterations=8, erosion_iterations=32),
    "accum16_iter32": dict(erosion_accum_iterations=16, erosion_iterations=32),
    "inc1_accum8": dict(erosion_incision=1.0, erosion_accum_iterations=8),
    "inc1_accum8_iter32": dict(erosion_incision=1.0, erosion_accum_iterations=8, erosion_iterations=32),
    "inc3": dict(erosion_incision=3.0),
    "inc3_iter48": dict(erosion_incision=3.0, erosion_iterations=48),
    "seed900": dict(erosion_seed_amplitude=900.0),
    "diff0": dict(erosion_diffusion=0.0),
    "ceil2": dict(erosion_slope_ceiling_steps=2.0),
    "gate3": dict(erosion_slope_gate_steps=3.0),
    "bound4": dict(bound_tolerance_sigmas=4.0),
    "nobound": dict(bound_tolerance_sigmas=0.0),
    "mfd8": dict(erosion_mfd_exponent=8.0),
    "all_up": dict(erosion_incision=3.0, erosion_iterations=48, erosion_diffusion=0.02, erosion_slope_ceiling_steps=2.0, erosion_mfd_exponent=8.0),
    "channels_off": dict(channels_enabled=False),
    "channels_on": dict(channels_enabled=True),
    "c_d120_a25": dict(channels_depth_levels=120.0, channels_acc_min=25.0),
    "c_d120_a15": dict(channels_depth_levels=120.0, channels_acc_min=15.0),
    "c_d250_a30": dict(channels_depth_levels=250.0, channels_acc_min=30.0),
    "c_d500_a25": dict(channels_depth_levels=500.0, channels_acc_min=25.0),
    "mfd2_accum8_iter32": dict(erosion_mfd_exponent=2.0, erosion_accum_iterations=8, erosion_iterations=32),
}

def vanilla_cutoff():
    van = M.load16(M.GAME / "map_data/heightmap.png")
    accs, rows = [], []
    for y, x in M.VANILLA_CROPS:
        crop = van[y:y + 1024, x:x + 1024]; land = crop > M.VANILLA_WATER
        accs.append((crop, land, M.accumulation_field(crop, land)))
    cut = float(np.percentile(np.concatenate([a[2][a[1]] for a in accs]), 98))
    for crop, land, _ in accs:
        dd, ch, _a = M.drainage_density(crop, land, cutoff=cut)
        vu = M.valley_v_or_u(crop, ch, land)
        g = P.gradient_shape(crop, land, 0.74195)
        rows.append((dd["channel_share"], vu["median_width_ratio"], g["grad_kurtosis"]))
    return cut, np.mean(rows, 0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="thay"); ap.add_argument("--pad", type=int, default=128)
    ap.add_argument("--variant", nargs="*"); ap.add_argument("--csv")
    ap.add_argument("--out-dir", default="/tmp/claude-1000/tf121_npy")
    a = ap.parse_args()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    cut, van = vanilla_cutoff()
    print(f"vanilla: drainage {van[0]:.4f}  V/U {van[1]:.2f}  grad kurtosis {van[2]:.2f}  cutoff {cut:.1f}")
    f = 2
    y0, x0, y1, x1 = REGIONS[a.region]
    ys = slice(max(0, y0*f - a.pad), y1*f + a.pad); xs = slice(max(0, x0*f - a.pad), x1*f + a.pad)
    base_full, land_full, tcode_full, tkeys, body_full, width_full = H2.canvas_inputs_2x(H2.CACHE_DIR)
    base, land, tcode, body, width = H2.crop_all((base_full, land_full, tcode_full, body_full, width_full), ys, xs)
    del base_full, land_full, tcode_full, body_full, width_full
    shipped = H2._shipped_cfg()
    base_cfg = replace(shipped, deterrace_sigma_px=shipped.deterrace_sigma_px*f, gain_blur_px=shipped.gain_blur_px*f,
        coast_smooth_px=shipped.coast_smooth_px*f, wall_spread_window_px=max(1, round(shipped.wall_spread_window_px*f)),
        wall_spread_sigma_px=shipped.wall_spread_sigma_px*f, bound_window_px=max(1, round(shipped.bound_window_px*f)),
        source_adaptive_window_px=shipped.source_adaptive_window_px*f)
    rows = []
    for name in (a.variant or list(VARIANTS)):
        cfg = replace(base_cfg, **VARIANTS[name]); t0 = time.time()
        res, _ = hd.apply(base.copy(), land_mask=land, terrain_code=tcode, terrain_keys=tkeys, river_body=body,
            river_width_index=width, km_per_px=1.4839/f, water_level=4883, max_level=49205, cfg=cfg, resolution_factor=f)
        res = np.asarray(res)
        inner = land.copy()
        from scipy.ndimage import binary_erosion
        inner = binary_erosion(land, iterations=8)
        dd, ch, _a = M.drainage_density(res.astype(np.float32), inner, cutoff=cut)
        vu = M.valley_v_or_u(res.astype(np.float32), ch, inner)
        g = P.gradient_shape(res, inner, 0.74195)
        ridged = np.isin(tcode, [i for i, k in enumerate(tkeys) if k in cfg.ridged_classes]) & inner
        acc = M.accumulation_field(res.astype(np.float32), inner)
        sub = float(((acc >= cut) & ridged).sum()) / max(1, int(ridged.sum()))
        from scipy.ndimage import uniform_filter as _uf, binary_erosion as _be
        sel = _be(ridged, iterations=4); chs = (acc >= cut) & sel
        dd_ = (_uf(res.astype(np.float32), 15) - res)
        print("      ridged-only: V/U %s  channel depth median %.0f (vanilla 268)" % (M.valley_v_or_u(res.astype(np.float32), chs, sel)["median_width_ratio"], np.median(dd_[chs]) if chs.any() else 0))
        print("      ridged-class share of land %.2f, drainage on ridged classes %.4f (%.2fx)" % (ridged.sum()/inner.sum(), sub, sub/van[0]))
        r = (a.region, name, dd["channel_share"], vu["median_width_ratio"], g["grad_kurtosis"], time.time()-t0)
        print("  %-22s drainage %.4f (%.2fx)  V/U %s  kurt %.2f  %.0fs" % (name, r[2], r[2]/van[0], r[3], r[4], r[5]))
        rows.append(r); np.save(out / f"{a.region}_{name}.npy", res)
    if a.csv:
        new = not Path(a.csv).exists()
        with open(a.csv, "a", newline="") as fh:
            w = csv.writer(fh)
            if new: w.writerow(["region","variant","drainage","vu_ratio","grad_kurtosis","secs"])
            w.writerows(rows)
main()
