"""Card 28: Isaac Sim renders of a NuRec USDZ under declared render-setting candidates (Isaac Sim python).

    python isaac_c28.py SPLAT.usdz VIEWS.json OUT_DIR CANDIDATES.json

CANDIDATES.json maps a name to carb settings ({"/rtx/post/tonemap/op": 0, ...}); the name "hdr_raw" means the HdrColor
annotator clipped to [0, 1] with no setting change. Per view (isaac_heldout.py's camera rule, the USDZ as a sublayer as in
card 27) and candidate: OUT_DIR/<name>_<i>.png. Settings go back to their defaults after each candidate.
A candidate key "_pad_even": true (card 31) is not a setting: for an odd image width it renders one column wider with the
same fx, fy, cx, cy (the film window extended right by a pixel) and keeps the first w columns.
Writes OUT_DIR/isaac_c28.json with the Isaac build and the defaults seen.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from isaac_heldout import usd_camera  # noqa: E402


def main():
    usdz, views_json, out, cand_json = sys.argv[1:5]
    views, cands = json.load(open(views_json)), json.load(open(cand_json))
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": views[0]["w"], "height": views[0]["h"]})
    import carb
    import omni.replicator.core as rep
    import omni.usd
    from PIL import Image
    from pxr import Gf, UsdGeom
    st = carb.settings.get_settings()
    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.GetRootLayer().subLayerPaths.append(os.path.abspath(usdz))
    UsdGeom.Xform.Define(stage, "/World")
    for _ in range(60):
        app.update()
    keys = sorted({k for c in cands.values() for k in c if not k.startswith("_")})
    defaults = {k: st.get(k) for k in keys}
    if any(x is None for x in defaults.values()):  # a setting with no default could not be restored between candidates
        json.dump({"error": "setting without a default", "defaults": defaults}, open(os.path.join(out, "isaac_c28.json"), "w"))
        app.close(); sys.exit(3)
    try:  # the running build: a pip install (manip's venv) has no ~/IsaacSim/VERSION of its own
        import importlib.metadata as md
        build = "pip " + md.version("isaacsim")
    except Exception:
        build = open(os.path.expanduser("~/IsaacSim/VERSION")).read().strip()
    info = {"isaac_sim": build, "usdz": os.path.basename(usdz),
            "defaults": defaults, "auto_exposure": st.get("/rtx/post/histogram/enabled"),
            "logged": {k: st.get(k) for k in ("/rtx/rendermode", "/rtx/post/aa/op", "/rtx/post/dlss/execMode",
                                                "/rtx/rtpt/gaussian/maxGaussiansToAccumulate")},
            "aa_op": st.get("/rtx/post/aa/op"), "dlss_exec_mode": st.get("/rtx/post/dlss/execMode"), "dlss_supported": st.get("/rtx-transient/post/dlss/supported"), "candidates": cands, "views": []}
    def camera_rp(v, W):  # a camera and render product W px wide, same pixel intrinsics (W = w + 1 extends the window)
        attrs, M = usd_camera(dict(v, w=W))
        path = f"/World/cam_{v['index']}_{W}"
        cam = UsdGeom.Camera.Define(stage, path)
        cam.CreateFocalLengthAttr(attrs["focalLength"]); cam.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
        cam.CreateVerticalApertureAttr(attrs["verticalAperture"])
        cam.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
        cam.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
        UsdGeom.Xformable(cam).AddTransformOp().Set(Gf.Matrix4d(*M.T.reshape(-1).tolist()))
        return rep.create.render_product(path, (W, v["h"]))

    for v in views:
        row = {"index": v["index"], "name": v["name"]}
        width = {n: v["w"] + (1 if c.get("_pad_even") and v["w"] % 2 else 0) for n, c in cands.items()}
        for W in sorted(set(width.values())):  # one render product alive at a time (card 31 critic)
            rp = camera_rp(v, W)
            for name in [n for n in cands if width[n] == W]:
                sets = {k: x for k, x in cands[name].items() if not k.startswith("_")}
                for k, x in sets.items():
                    st.set(k, x)
                row[name + "_settings_read_back"] = {k: st.get(k) for k in sorted(set(sets) | {"/rtx/post/aa/op", "/rtx/post/dlss/execMode"})}
                a = rep.AnnotatorRegistry.get_annotator("HdrColor" if name == "hdr_raw" else "rgb")
                a.attach(rp.path)
                for _ in range(3):
                    rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
                d = np.asarray(a.get_data())[..., :3]
                a.detach()
                if d.shape[:2] != (v["h"], W):
                    raise RuntimeError(f"{name} view {v['index']}: got {d.shape[:2]}, expected {(v['h'], W)}")
                d = d[:, :v["w"]]
                row[name + "_render_width"] = W
                img = (np.clip(d, 0, 1) * 255).round().astype(np.uint8) if name == "hdr_raw" else d.astype(np.uint8)
                Image.fromarray(img).save(os.path.join(out, f"{name}_{v['index']}.png"))
                row[name] = round(float(img.mean()), 2)
                for k in sets:
                    if defaults[k] is not None:
                        st.set(k, defaults[k])
            rp.destroy()
        info["views"].append(row)
        print("[isaac_c28]", json.dumps(row), flush=True)
    json.dump(info, open(os.path.join(out, "isaac_c28.json"), "w"), indent=1)
    app.close()


if __name__ == "__main__":
    main()
