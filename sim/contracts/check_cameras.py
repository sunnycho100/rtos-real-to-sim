"""Acceptance check for robot cameras (docs/architecture-v2.md section 2.3).

  python sim/contracts/check_cameras.py sim/manip/cameras/<scene>.json twins/<scene>/<version>
  python sim/contracts/check_cameras.py      self-check

Each camera centre must lie inside the twin's bbox_m and above one of its free_floor polygons.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_twin import _inside  # noqa: E402

KEYS = ("name", "robot", "T_twin_from_cam", "fx", "fy", "cx", "cy", "w", "h")


def check(cams, twin):
    out = []
    lo, hi = np.asarray(twin["bbox_m"], float)
    for c in cams:
        miss = [k for k in KEYS if k not in c]
        if miss:
            out.append(f"{c.get('name')}: missing {miss}")
            continue
        p = np.asarray(c["T_twin_from_cam"], float)[:3, 3]
        if (p < lo).any() or (p > hi).any():
            out.append(f"{c['name']}: centre {p.round(3).tolist()} outside bbox_m")
        if p[2] <= 0 or not any(_inside(p[None, :2], poly)[0] for poly in twin["free_floor"]):
            out.append(f"{c['name']}: centre {p.round(3).tolist()} not above free_floor")
    return out


def _selfcheck():
    twin = {"bbox_m": [[-2, -2, 0], [2, 2, 3]], "free_floor": [[[-1, -1], [1, -1], [1, 1], [-1, 1]]]}
    T = np.eye(4)
    T[:3, 3] = (0.5, 0.0, 1.2)
    cam = {"name": "g1_head", "robot": "g1", "T_twin_from_cam": T.tolist(),
           "fx": 600, "fy": 600, "cx": 320, "cy": 240, "w": 640, "h": 480}
    assert check([cam], twin) == []
    T[:3, 3] = (1.5, 0.0, 1.2)
    assert any("free_floor" in p for p in check([dict(cam, T_twin_from_cam=T.tolist())], twin))
    T[:3, 3] = (0.5, 0.0, 3.5)
    assert any("bbox" in p for p in check([dict(cam, T_twin_from_cam=T.tolist())], twin))
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _selfcheck()
    else:
        cams = json.load(open(sys.argv[1]))
        twin = json.load(open(os.path.join(sys.argv[2], "twin.json")))
        problems = check(cams, twin)
        print("ok" if not problems else "\n".join(problems))
        sys.exit(1 if problems else 0)
