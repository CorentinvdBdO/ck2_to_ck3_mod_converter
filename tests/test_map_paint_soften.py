"""`ck2ck3.map.paint_soften`: a hard patch edge becomes a ramp (docs/step_map_paint.md section 13)."""
import numpy as np

from ck2ck3.map import paint_soften


def _two_patch(h=24, w=48):
    index = np.zeros((h, w, 4), np.uint8)
    inten = np.zeros((h, w, 4), np.uint8)
    index[:, : w // 2] = (10, 11, 12, 10)
    index[:, w // 2 :] = (20, 21, 22, 20)
    inten[...] = (143, 64, 48, 0)
    return index, inten


def _max_colour_step(index, inten):
    """largest neighbour step of the weighted 'colour' (the ordinal value stands for a colour)."""
    c = (index.astype(float) * inten / 255.0).sum(-1)
    return float(np.abs(np.diff(c, axis=1)).max())


def test_hard_edge_becomes_ramp_and_weights_stay_a_distribution():
    index, inten = _two_patch()
    before = _max_colour_step(index, inten)
    assert before > 9
    ni, nw = paint_soften.soften(index, inten, sigma=2.0, quantize=16, tile=16)
    assert ni.shape == index.shape and nw.shape == inten.shape
    assert (nw.astype(int).sum(-1) == 255).all()
    assert _max_colour_step(ni, nw) < before / 2
    # interiors are untouched
    assert (ni[:, 2] == index[:, 2]).all() and (nw[:, 2] == inten[:, 2]).all()
    assert (ni[:, -3] == index[:, -3]).all()


def test_no_weight_texels_and_ordinal_zero_are_left_alone():
    index, inten = _two_patch()
    inten[:, :4] = 0  # water/padding carried no weight
    ni, nw = paint_soften.soften(index, inten, sigma=2.0, quantize=16, tile=16)
    assert (nw[:, :4] == 0).all() and (ni[:, :4] == index[:, :4]).all()
    live = nw > 0
    assert (ni[live] >= 10).all()  # never writes ordinal 0 into a live channel
