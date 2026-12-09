"""Card 27: Isaac Sim RTX renders of a NuRec USDZ at the held-out views, four outputs per view (Isaac Sim python).

    python isaac_c27.py SPLAT.usdz VIEWS.json OUT_DIR [ONLY_INDEX]

The USDZ is a sublayer of a new z-up stage, unmoved (--no-transform export, dataset frame). Per view, on our own camera and render product (isaac_heldout.py's camera rule):
  ldr_<i>.png   LdrColor with the default renderer settings (arm R on cap3m.usdz)
  hdr_<i>.npy   HdrColor, float16, the radiance before any tone mapping (arm B's input)
  ae_<i>.png    LdrColor with RTX auto-exposure on (/rtx/post/histogram/enabled, arm C)
and, when the USDZ carries PPISP SPG shaders on its exported RenderProducts (3DGRUT spg-runtime export):
  spg_<i>.png   LdrColor of the exported validation RenderProduct, its camera retargeted to our camera (arm A)
Writes OUT_DIR/isaac_c27.json: Isaac Sim build, settings seen, which outputs each view produced and any errors.
"""
import json
import os
import sys
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from isaac_heldout import usd_camera  # noqa: E402

AE = "/rtx/post/histogram/enabled"


def main():
    usdz, views_json, out = sys.argv[1:4]
    views = json.load(open(views_json))
    if len(sys.argv) > 4:
        views = [v for v in views if v["index"] == int(sys.argv[4])]
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": views[0]["w"], "height": views[0]["h"]})
    import carb
    import omni.replicator.core as rep
    import omni.usd
    from PIL import Image
    from pxr import Gf, Usd, UsdGeom
    settings = carb.settings.get_settings()
    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.GetRootLayer().subLayerPaths.append(os.path.abspath(usdz))  # a sublayer, not a reference: the exported
    UsdGeom.Xform.Define(stage, "/World")  # RenderProducts sit outside the default prim, under /Render
    for _ in range(60):
        app.update()
    rps = [p for p in stage.Traverse() if p.GetTypeName() == "RenderProduct"]
    spg_rps = [p for p in rps if any(c.GetTypeName() == "Shader" for c in Usd.PrimRange(p))]
    val_rp = next((p for p in spg_rps if "val" in p.GetPath().pathString.lower()), spg_rps[0] if spg_rps else None)
    info = {"isaac_sim": open(os.path.expanduser("~/IsaacSim/VERSION")).read().strip(), "usdz": os.path.basename(usdz),
            "auto_exposure_default": settings.get(AE), "tonemap_op": settings.get("/rtx/post/tonemap/op"),
            "render_products": [p.GetPath().pathString for p in rps], "spg_render_products": [p.GetPath().pathString for p in spg_rps],
            "spg_render_product_used": val_rp.GetPath().pathString if val_rp else None, "views": []}

    def grab(rp_path, name, kind="rgb"):
        a = rep.AnnotatorRegistry.get_annotator(kind)
        a.attach(rp_path)
        for _ in range(3):
            rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
        d = np.asarray(a.get_data())
        a.detach()
        if kind == "rgb":
            Image.fromarray(d[..., :3].astype(np.uint8)).save(os.path.join(out, name))
        else:
            np.save(os.path.join(out, name), d[..., :3].astype(np.float16))
        return float(d[..., :3].mean())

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
        for key, fn in (("ldr", lambda: grab(rp.path, f"ldr_{i}.png")), ("hdr", lambda: grab(rp.path, f"hdr_{i}.npy", "HdrColor"))):
            try:
                row[key + "_mean"] = fn()
            except Exception:
                row["errors"][key] = traceback.format_exc(limit=2)
        try:
            settings.set(AE, True)
            row["ae_mean"] = grab(rp.path, f"ae_{i}.png")
        except Exception:
            row["errors"]["ae"] = traceback.format_exc(limit=2)
        finally:
            settings.set(AE, info["auto_exposure_default"] if info["auto_exposure_default"] is not None else False)
        rp.destroy()
        if val_rp is not None:
            try:
                val_rp.GetRelationship("camera").SetTargets([path])
                val_rp.GetAttribute("resolution").Set(Gf.Vec2i(v["w"], v["h"]))
                row["spg_mean"] = grab(val_rp.GetPath().pathString, f"spg_{i}.png")
            except Exception:
                row["errors"]["spg"] = traceback.format_exc(limit=2)
        info["views"].append(row)
        print("[isaac_c27]", json.dumps(row), flush=True)
    json.dump(info, open(os.path.join(out, "isaac_c27.json"), "w"), indent=1)
    app.close()


if __name__ == "__main__":
    main()
