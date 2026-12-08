"""Isaac Sim RTX render of a NuRec USDZ at the cameras grut_heldout.py wrote (milestone R2).

    python isaac_heldout.py SPLAT.usdz VIEWS.json OUT_DIR [SUBFRAMES]     (Isaac Sim python, headless)
    python isaac_heldout.py                                               self-check (numpy only)

The USDZ is referenced under /World/Recon in a new stage (never opened as the root layer) with no transform, so it
stays in the dataset frame the views are in (--no-transform export). Each view gets a USD camera with the view's
pinhole intrinsics (focal length, apertures and aperture offsets from fx, fy, cx, cy) and its OpenCV camera-to-world
turned into USD's camera axes, then one RTX frame at the view's resolution with the default renderer settings
(what a user of the twin sees). Writes OUT_DIR/isaac_<index>.png and OUT_DIR/isaac_render.json.
"""
import json
import os
import sys

import numpy as np

HAP = 20.955  # horizontal aperture in mm; any value works, focal length scales with it


def usd_camera(view):
    """Camera attributes and the column-vector camera-to-world matrix in USD axes (x right, y up, looks down -z)."""
    fx, fy, cx, cy, w, h = (view[k] for k in ("fx", "fy", "cx", "cy", "w", "h"))
    focal = fx * HAP / w
    vap = h * focal / fy
    attrs = {"focalLength": focal, "horizontalAperture": HAP, "verticalAperture": vap,
             "horizontalApertureOffset": (w / 2 - cx) * HAP / w, "verticalApertureOffset": (cy - h / 2) * vap / h}
    M = np.asarray(view["T_world_from_cam"], float).copy()
    M[:3, :3] = M[:3, :3] @ np.diag([1.0, -1.0, -1.0])  # OpenCV camera axes -> USD camera axes
    return attrs, M


def project_usd(attrs, M, p, w, h):
    """Pixel (u, v) of world point p through a USD camera, by USD's own frustum rule: the film window is the aperture
    shifted by the aperture offset, at the focal length. Used only by the self-check."""
    pc = np.linalg.inv(M) @ np.r_[p, 1.0]
    x, y = pc[0] / -pc[2], pc[1] / -pc[2]  # tangents, y up
    f = attrs["focalLength"]
    xs = (x * f - attrs["horizontalApertureOffset"]) / attrs["horizontalAperture"]
    ys = (y * f - attrs["verticalApertureOffset"]) / attrs["verticalAperture"]
    return (xs + 0.5) * w, (0.5 - ys) * h


def main():
    usdz, views_json, out = sys.argv[1:4]
    subframes = int(sys.argv[4]) if len(sys.argv) > 4 else 32
    views = json.load(open(views_json))
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": views[0]["w"], "height": views[0]["h"]})
    import omni.replicator.core as rep
    import omni.usd
    from PIL import Image
    from pxr import Gf, UsdGeom
    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, "/World")
    recon = UsdGeom.Xform.Define(stage, "/World/Recon").GetPrim()
    recon.GetReferences().AddReference(os.path.abspath(usdz))
    for _ in range(60):
        app.update()
    meta = []
    for v in views:
        attrs, M = usd_camera(v)
        path = f"/World/cam_{v['index']}"
        cam = UsdGeom.Camera.Define(stage, path)
        cam.CreateFocalLengthAttr(attrs["focalLength"])
        cam.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
        cam.CreateVerticalApertureAttr(attrs["verticalAperture"])
        cam.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
        cam.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
        UsdGeom.Xformable(cam).AddTransformOp().Set(Gf.Matrix4d(*M.T.reshape(-1).tolist()))  # USD rows
        rp = rep.create.render_product(path, (v["w"], v["h"]))
        rgb = rep.AnnotatorRegistry.get_annotator("rgb")
        rgb.attach([rp])
        for _ in range(3):
            rep.orchestrator.step(rt_subframes=subframes, delta_time=0.0)
        img = np.asarray(rgb.get_data())[..., :3]
        Image.fromarray(img.astype(np.uint8)).save(os.path.join(out, f"isaac_{v['index']}.png"))
        rgb.detach()
        rp.destroy()
        meta.append({"index": v["index"], "name": v["name"], "w": v["w"], "h": v["h"], "mean_rgb": img.reshape(-1, 3).mean(0).round(2).tolist()})
        print("[isaac_heldout]", meta[-1], flush=True)
    try:
        import importlib.metadata as md
        version = md.version("isaacsim")
    except Exception:
        version = open("/isaac-sim/VERSION").read().strip() if os.path.exists("/isaac-sim/VERSION") else "unknown"
    json.dump({"isaac_sim": version, "subframes": subframes, "views": meta}, open(os.path.join(out, "isaac_render.json"), "w"), indent=1)
    app.close()


def selfcheck():
    """A world point seen by an OpenCV pinhole lands on the same pixel through the USD camera built from it."""
    from scipy.spatial.transform import Rotation
    fx, fy, cx, cy, w, h = 1700.0, 1690.0, 1040.0, 680.0, 2069, 1378
    R = Rotation.from_euler("xyz", [20, -35, 80], degrees=True).as_matrix()
    T = np.eye(4); T[:3, :3] = R; T[:3, 3] = [1.0, -2.0, 1.5]
    view = {"fx": fx, "fy": fy, "cx": cx, "cy": cy, "w": w, "h": h, "T_world_from_cam": T.tolist()}
    attrs, M = usd_camera(view)
    rng = np.random.default_rng(0)
    for _ in range(20):
        pc = np.r_[rng.uniform(-2, 2, 2), rng.uniform(2, 10)]  # OpenCV camera frame, in front
        u, v = fx * pc[0] / pc[2] + cx, fy * pc[1] / pc[2] + cy
        pw = R @ pc + T[:3, 3]
        uu, vv = project_usd(attrs, M, pw, w, h)
        assert abs(uu - u) < 1e-6 and abs(vv - v) < 1e-6, ((u, v), (uu, vv))
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
