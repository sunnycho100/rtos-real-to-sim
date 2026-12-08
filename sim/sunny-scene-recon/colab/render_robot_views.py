"""Robot cameras (sim/manip/cameras/<scene>.json, twin frame) -> views.json in the recon frame, for isaac_heldout.py.

    python render_robot_views.py CAMERAS.json TWIN_DIR IMAGES.txt OUT_VIEWS.json
    python render_robot_views.py                                                    self-check

No ground truth exists at a robot viewpoint, so each view also records max_dist_to_train_cam_m: the distance from
its centre to the nearest training camera centre (IMAGES.txt, recon frame), the number twin.json validated_cameras
carries. Render with: python isaac_heldout.py splat.usdz OUT_VIEWS.json OUT_DIR (milestone R6).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_check import centres_from_images_txt  # noqa: E402


def to_recon(cams, T_twin_from_recon, train_centres):
    Ti = np.linalg.inv(np.asarray(T_twin_from_recon, float))
    out = []
    for i, c in enumerate(cams):
        M = Ti @ np.asarray(c["T_twin_from_cam"], float)
        d = float(np.linalg.norm(train_centres - M[:3, 3], axis=1).min())
        out.append({"index": i, "name": c["name"], "robot": c.get("robot"), "T_world_from_cam": M.tolist(),
                    "fx": c["fx"], "fy": c["fy"], "cx": c["cx"], "cy": c["cy"], "w": c["w"], "h": c["h"],
                    "max_dist_to_train_cam_m": round(d, 3)})
    return out


def main():
    cams_json, tdir, images, out = sys.argv[1:5]
    t = json.load(open(os.path.join(tdir, "twin.json")))
    views = to_recon(json.load(open(cams_json)), t["frame"]["T_twin_from_recon"], centres_from_images_txt(images))
    json.dump(views, open(out, "w"), indent=1)
    for v in views:
        print(v["name"], "nearest training camera", v["max_dist_to_train_cam_m"], "m")


def selfcheck():
    T = np.eye(4)
    T[2, 3] = -1.5  # recon floor at z = 1.5
    cam = np.eye(4)
    cam[:3, 3] = [1.0, 0.0, 1.0]
    v = to_recon([{"name": "ext", "T_twin_from_cam": cam.tolist(), "fx": 500, "fy": 500, "cx": 320, "cy": 240,
                   "w": 640, "h": 480}], T, np.array([[1.0, 0.0, 2.5], [9.0, 9.0, 9.0]]))[0]
    assert np.allclose(np.asarray(v["T_world_from_cam"])[:3, 3], [1.0, 0.0, 2.5]), v
    assert v["max_dist_to_train_cam_m"] == 0.0
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
