"""Card 28: Isaac Sim renders of a NuRec USDZ under declared render-setting candidates (Isaac Sim python).

    python isaac_c28.py SPLAT.usdz VIEWS.json OUT_DIR CANDIDATES.json

CANDIDATES.json maps a name to carb settings ({"/rtx/post/tonemap/op": 0, ...}); the name "hdr_raw" means the HdrColor
annotator clipped to [0, 1] with no setting change. Per view (isaac_heldout.py's camera rule, the USDZ as a sublayer as in
card 27) and candidate: OUT_DIR/<name>_<i>.png. Settings go back to their defaults after each candidate.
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
    keys = sorted({k for c in cands.values() for k in c})
    defaults = {k: st.get(k) for k in keys}
    try:  # the running build: a pip install (manip's venv) has no ~/IsaacSim/VERSION of its own
        import importlib.metadata as md
        build = "pip " + md.version("isaacsim")
    except Exception:
        build = open(os.path.expanduser("~/IsaacSim/VERSION")).read().strip()
    info = {"isaac_sim": build, "usdz": os.path.basename(usdz),
            "defaults": defaults, "auto_exposure": st.get("/rtx/post/histogram/enabled"), "candidates": cands, "views": []}
    for v in views:
        attrs, M = usd_camera(v)
        path = f"/World/cam_{v['index']}"
        cam = UsdGeom.Camera.Define(stage, path)
        cam.CreateFocalLengthAttr(attrs["focalLength"]); cam.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
        cam.CreateVerticalApertureAttr(attrs["verticalAperture"])
        cam.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
        cam.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
        UsdGeom.Xformable(cam).AddTransformOp().Set(Gf.Matrix4d(*M.T.reshape(-1).tolist()))
        rp = rep.create.render_product(path, (v["w"], v["h"]))
        row = {"index": v["index"], "name": v["name"]}
        for name, sets in cands.items():
            for k, x in sets.items():
                st.set(k, x)
            a = rep.AnnotatorRegistry.get_annotator("HdrColor" if name == "hdr_raw" else "rgb")
            a.attach(rp.path)
            for _ in range(3):
                rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
            d = np.asarray(a.get_data())[..., :3]
            a.detach()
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
