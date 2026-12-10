"""Card 30: PPISP Gaussians in Isaac Sim, per view (Isaac Sim python).

    python isaac_c30.py PPISP_SPG.usdz VIEWS.json OUT_DIR

The USDZ (3DGRUT spg-runtime export with the controller) is a sublayer of a new stage, unmoved. Per view (isaac_heldout.py's
camera rule):
  hdr_<i>.npy  HdrColor on our own replicator render product (arm B's input)
  ldr_<i>.png  LdrColor there with card 28's setting (Linear tone map, sRGB on), a diagnostic
  spg_<i>.png  LdrColor of the exported training RenderProduct /Render/dslr_images_undistorted, whose PPISP chain (controller
               pool, controller, PPISPAuto, LdrColor rewired) the export wired; its camera is retargeted to our camera and a
               replicator HydraTexture is pointed at it (card 27 read the validation RenderProduct, which had no PPISP shader,
               through an annotator alone, which returned an empty image). Arm A. An empty image is recorded as spg_empty;
               any other exception is a script fault.
Writes OUT_DIR/isaac_c30.json with the build, settings and per-view errors.
"""
import json
import os
import sys
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from isaac_heldout import usd_camera  # noqa: E402

RP = "/Render/dslr_images_undistorted"
TONE = {"/rtx/post/tonemap/op": 1, "/rtx/post/tonemap/enableSrgbToGamma": True}


def main():
    usdz, views_json, out = sys.argv[1:4]
    views = json.load(open(views_json))
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": views[0]["w"], "height": views[0]["h"]})
    import carb
    import omni.replicator.core as rep
    import omni.usd
    from omni.replicator.core.scripts.utils.viewport_manager import HydraTexture
    from PIL import Image
    from pxr import Gf, UsdGeom
    st = carb.settings.get_settings()
    for k, x in TONE.items():
        st.set(k, x)
    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.GetRootLayer().subLayerPaths.append(os.path.abspath(usdz))
    UsdGeom.Xform.Define(stage, "/World")
    for _ in range(60):
        app.update()
    rp_prim = stage.GetPrimAtPath(RP)
    try:
        import importlib.metadata as md
        build = "pip " + md.version("isaacsim")
    except Exception:
        build = open(os.path.expanduser("~/IsaacSim/VERSION")).read().strip()
    info = {"isaac_sim": build, "tone": TONE, "aa_op": st.get("/rtx/post/aa/op"), "exported_rp_valid": bool(rp_prim and rp_prim.IsValid()),
            "exported_rp_children": [c.GetName() for c in rp_prim.GetChildren()] if rp_prim else [], "views": []}

    def grab(path, kind):
        a = rep.AnnotatorRegistry.get_annotator(kind)
        a.attach(path)
        for _ in range(3):
            rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
        d = np.asarray(a.get_data())
        a.detach()
        if d.size == 0:
            raise RuntimeError(f"empty {kind} from {path}")
        return d[..., :3]

    for v in views:
        i, row = v["index"], {"index": v["index"], "name": v["name"], "errors": {}}
        attrs, M = usd_camera(v)
        path = f"/World/cam_{i}"
        cam = UsdGeom.Camera.Define(stage, path)
        cam.CreateFocalLengthAttr(attrs["focalLength"]); cam.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
        cam.CreateVerticalApertureAttr(attrs["verticalAperture"])
        cam.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
        cam.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
        UsdGeom.Xformable(cam).AddTransformOp().Set(Gf.Matrix4d(*M.T.reshape(-1).tolist()))
        rp = rep.create.render_product(path, (v["w"], v["h"]))
        try:
            np.save(os.path.join(out, f"hdr_{i}.npy"), grab(rp.path, "HdrColor").astype(np.float16))
            Image.fromarray(grab(rp.path, "rgb").astype(np.uint8)).save(os.path.join(out, f"ldr_{i}.png"))
        except Exception:
            row["errors"]["own_rp"] = traceback.format_exc(limit=2)
        rp.destroy()
        try:
            rp_prim.GetRelationship("camera").SetTargets([path])
            rp_prim.GetAttribute("resolution").Set(Gf.Vec2i(v["w"], v["h"]))
            tex = HydraTexture(name=f"c30_spg_{i}", camera_path=path, resolution=(v["w"], v["h"]), render_product_path=RP)
            Image.fromarray(grab(tex.path, "rgb").astype(np.uint8)).save(os.path.join(out, f"spg_{i}.png"))
            tex.destroy()
            if not stage.GetPrimAtPath(RP).IsValid():
                raise RuntimeError("exported RenderProduct gone after HydraTexture.destroy")
        except Exception as e:
            row["errors"]["spg"] = traceback.format_exc(limit=3)
            row["spg_empty"] = str(e).startswith("empty rgb")  # shaders gave no image (A drops) versus a script fault (card stops)
        info["views"].append(row)
        print("[isaac_c30]", json.dumps(row), flush=True)
    json.dump(info, open(os.path.join(out, "isaac_c30.json"), "w"), indent=1)
    app.close()


if __name__ == "__main__":
    main()
