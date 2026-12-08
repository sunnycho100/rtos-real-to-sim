"""Strip-aligned CooHOI pair layouts, for a scan whose free floor is one straight strip.

CooHOI places the box 0.5 to 2 m from the layout centre and the target 1.5 to 4 m from the box, both at any angle,
so a carry can end up to about 6 m sideways. Here both stay on the strip's axis: the box at 0.5 to 2 m along it
(lateral offset inside the strip, distance from the centre still 0.5 to 2 m) and the target 1.5 to 4 m further
along it (same lateral offset), never closer than MARGIN to the strip's sides or ends. These are a subset of
CooHOI's own random layouts (angles near 0 or 180 degrees), so they stay inside the policy's training distribution.
Positions are in the strip frame (x along the strip, centre at 0); coohoi_env rotates them by the strip's yaw.

  python strip.py      self-check: every sampled box and target lies inside the strip, distances as CooHOI's
"""
import math

import torch

MARGIN = 0.3  # lead's rule for F4b: every point at least 0.3 m inside the strip's edge


def layout(k, half_width, half_len, gen=None, device="cpu"):
    """(box_xy, target_xy), each (k, 2), in the strip frame."""
    rand = lambda lo, hi: lo + (hi - lo) * torch.rand(k, generator=gen, device=device)  # noqa: E731
    lat = half_width - MARGIN
    assert lat >= 0 and half_len - MARGIN >= 2.0 + 1.5, "strip too small for CooHOI's distances"
    y = rand(-lat, lat)
    side = torch.where(torch.rand(k, generator=gen, device=device) < 0.5, -1.0, 1.0)
    r = torch.maximum(rand(0.5, 2.0), y.abs())  # box distance from the centre, as CooHOI's 0.5 to 2 m
    bx = side * torch.sqrt(r ** 2 - y ** 2)
    d = rand(1.5, 4.0)
    away = torch.where(torch.rand(k, generator=gen, device=device) < 0.5, -1.0, 1.0)
    tx = bx + away * d
    tx = torch.where(tx.abs() > half_len - MARGIN, bx - away * d, tx)  # the other way always fits (|bx| <= 2, d <= 4)
    return torch.stack([bx, y], -1), torch.stack([tx, y], -1)


def rotate(xy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return torch.stack([c * xy[:, 0] - s * xy[:, 1], s * xy[:, 0] + c * xy[:, 1]], -1)


def _selfcheck():
    g = torch.Generator().manual_seed(0)
    for hw, hl in ((0.6, 4.45), (1.0, 4.45), (0.3, 3.8)):
        box, tar = layout(100000, hw, hl, g)
        for p in (box, tar):
            assert (p[:, 1].abs() <= hw - MARGIN + 1e-6).all() and (p[:, 0].abs() <= hl - MARGIN + 1e-6).all(), (hw, hl)
        r = box.norm(dim=-1)
        assert ((r >= 0.5 - 1e-3) & (r <= 2.0 + 1e-6)).all(), (r.min(), r.max())
        d = (tar - box).norm(dim=-1)
        assert ((d >= 1.5 - 1e-6) & (d <= 4.0 + 1e-6)).all(), (d.min(), d.max())
    p = rotate(torch.tensor([[1.0, 0.0]]), math.radians(90))
    assert torch.allclose(p, torch.tensor([[0.0, 1.0]]), atol=1e-6)
    print("ok")


if __name__ == "__main__":
    _selfcheck()
