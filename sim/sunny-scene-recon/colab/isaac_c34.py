"""Card 34: Isaac Sim renders the exported PPISP validation RenderProduct as exported (Isaac Sim python).

    python isaac_c34.py PPISP_SPG.usdz VIEWS.json OUT_DIR

The USDZ is opened as the root layer, so its customLayerData render settings apply as authored. The product
/Render/dslr_images_undistorted_val keeps its shaders, its camera (<cam>_val_ppisp, Kit's exposure neutralised by the
exporter) and its resolution; the active viewport's HydraTexture is pointed at it so it is rendered at all (card 27
attached an annotator to it with nothing rendering it). Held-out view i is time code i of the validation camera.
DLAA (/rtx/post/aa/op 4, card 31) on both tone candidates: "authored" (the layer's settings) and "card31" (card 31's
adopted tone map). Controls in the same session: plain_<i>.png, the same Gaussians through our own camera and render
product with card31's settings (no SPG graph; card 30's difference test and the attribution baseline), and posctl_0.png,
view 0 with PPISPAuto's CRF gammas doubled (if the graph reaches the image, the image changes). Per view:
OUT_DIR/<candidate>_<i>.png, the timeline time after rendering, and the camera pose and intrinsics at that time code
against VIEWS.json. Writes OUT_DIR/isaac_c34.json.
"""
import json
import os
import sys
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from isaac_heldout import usd_camera  # noqa: E402

PRODUCT = "/Render/dslr_images_undistorted_val"
AA = {"/rtx/post/aa/op": 4}
CANDS = {"authored": {}, "card31": {"/rtx/post/tonemap/op": 1, "/rtx/post/tonemap/enableSrgbToGamma": True}}


def pose_error(M_usd, view):
    """Translation (m) and rotation (degrees) between a USD camera-to-world matrix and a view's, both USD axes."""
    R = usd_camera(view)[1]
    dt = float(np.linalg.norm(M_usd[:3, 3] - R[:3, 3]))
    # chord form: arccos of the trace loses about 0.1 degree to float32 matrices near zero angle
    return dt, float(np.degrees(2 * np.arcsin(min(1.0, np.linalg.norm(M_usd[:3, :3] - R[:3, :3]) / (2 * np.sqrt(2))))))


def main():
    usdz, views_json, out = sys.argv[1:4]
    views = json.load(open(views_json))
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": views[0]["w"], "height": views[0]["h"]})
    import carb
    import omni.replicator.core as rep
    import omni.timeline
    import omni.usd
    from omni.kit.viewport.utility import get_active_viewport
    from PIL import Image
    from pxr import Gf, Usd, UsdGeom
    st = carb.settings.get_settings()
    omni.usd.get_context().open_stage(os.path.abspath(usdz))
    for _ in range(120):
        app.update()
    stage = omni.usd.get_context().get_stage()
    prod = stage.GetPrimAtPath(PRODUCT)
    cam_path = prod.GetRelationship("camera").GetTargets()[0] if prod else None
    w, h = (int(x) for x in prod.GetAttribute("resolution").Get())
    keys = sorted({k for c in CANDS.values() for k in c} | set(AA))
    info = {"isaac_sim": open(os.path.expanduser("~/IsaacSim/VERSION")).read().strip(), "usdz": os.path.basename(usdz),
            "authored_settings": {k: st.get(k) for k in keys}, "product": PRODUCT, "camera": str(cam_path),
            "resolution": [w, h], "time_codes_per_second": stage.GetTimeCodesPerSecond(), "views": []}
    for k, x in AA.items():
        st.set(k, x)
    vp = get_active_viewport()
    vp.resolution = (w, h)
    vp.render_product_path = PRODUCT
    for _ in range(10):
        app.update()
    info["viewport_render_product"] = str(vp.render_product_path)
    info["camera_after_bind"] = str(prod.GetRelationship("camera").GetTargets()[0])
    cam = UsdGeom.Camera(stage.GetPrimAtPath(cam_path))
    tl = omni.timeline.get_timeline_interface()
    authored = {k: st.get(k) for k in keys}

    def grab(rp_path, name, h, w):
        a = rep.AnnotatorRegistry.get_annotator("rgb")
        a.attach(rp_path)
        for _ in range(3):
            rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
        d = np.asarray(a.get_data())
        a.detach()
        if d.ndim != 3 or d.shape[:2] != (h, w):
            raise RuntimeError(f"{name}: got {d.shape}, expected {(h, w)}")
        Image.fromarray(d[..., :3].astype(np.uint8)).save(os.path.join(out, name + ".png"))
        return d[..., :3].astype(np.float64)

    def own_rp(v):  # card 31's own-camera path (isaac_c28.camera_rp without the pad)
        attrs, Mv = usd_camera(v)
        path = f"/World/c34_cam_{v['index']}"
        c = UsdGeom.Camera.Define(stage, path)
        c.CreateFocalLengthAttr(attrs["focalLength"]); c.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
        c.CreateVerticalApertureAttr(attrs["verticalAperture"])
        c.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
        c.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
        c.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
        UsdGeom.Xformable(c).AddTransformOp().Set(Gf.Matrix4d(*Mv.T.reshape(-1).tolist()))
        return rep.create.render_product(path, (w, h))
    for v in views:
        i, row = v["index"], {"index": v["index"], "name": v["name"], "errors": {}}
        tl.set_current_time(i / stage.GetTimeCodesPerSecond())
        for _ in range(5):
            app.update()
        row["timeline_before"] = tl.get_current_time()
        t = Usd.TimeCode(i)
        M = np.array(UsdGeom.Xformable(cam.GetPrim()).ComputeLocalToWorldTransform(t)).T  # Gf is row-vector
        row["pose_dt_m"], row["pose_dr_deg"] = pose_error(M, v)
        f, hap = cam.GetFocalLengthAttr().Get(t), cam.GetHorizontalApertureAttr().Get(t)
        vap, hoff = cam.GetVerticalApertureAttr().Get(t), cam.GetHorizontalApertureOffsetAttr().Get(t)
        voff = cam.GetVerticalApertureOffsetAttr().Get(t)
        row["fx_err_px"] = f * w / hap - v["fx"]
        row["fy_err_px"] = f * h / vap - v["fy"]
        row["cx_err_px"] = (w / 2 - hoff * w / hap) - v["cx"]
        row["cy_err_px"] = (h / 2 + voff * h / vap) - v["cy"]
        for name, sets in CANDS.items():
            try:
                for k, x in sets.items():
                    st.set(k, x)
                row[name + "_settings_read_back"] = {k: st.get(k) for k in keys}
                d = grab(PRODUCT, f"{name}_{i}", h, w)
                row[name + "_timeline_after"] = tl.get_current_time()
                row[name] = round(float(d.mean()), 2)
                if i == 0 and name == "authored":  # positive control: the CRF gammas doubled must change the image
                    sh = stage.GetPrimAtPath(PRODUCT + "/PPISPAuto")
                    old = {c: sh.GetAttribute(f"inputs:crfGamma{c}").Get() for c in "RGB"}
                    for c, x in old.items():
                        sh.GetAttribute(f"inputs:crfGamma{c}").Set(2 * x)
                    try:
                        row["posctl_mean_abs_diff"] = round(float(np.abs(grab(PRODUCT, "posctl_0", h, w) - d).mean()), 3)
                    finally:
                        for c, x in old.items():
                            sh.GetAttribute(f"inputs:crfGamma{c}").Set(x)
            except Exception:
                row["errors"][name] = traceback.format_exc(limit=2)
            finally:
                for k, x in authored.items():
                    if x is not None:
                        st.set(k, x)
        try:  # plain control: same Gaussians, our camera and product, card31's settings, no graph
            for k, x in CANDS["card31"].items():
                st.set(k, x)
            rp = own_rp(v)
            row["plain"] = round(float(grab(rp.path, f"plain_{i}", h, w).mean()), 2)
            rp.destroy()
        except Exception:
            row["errors"]["plain"] = traceback.format_exc(limit=2)
        finally:
            for k, x in authored.items():
                if x is not None:
                    st.set(k, x)
        info["views"].append(row)
        print("[isaac_c34]", json.dumps(row), flush=True)
    info["camera_at_end"] = str(prod.GetRelationship("camera").GetTargets()[0])
    info["viewport_render_product_at_end"] = str(vp.render_product_path)
    json.dump(info, open(os.path.join(out, "isaac_c34.json"), "w"), indent=1)
    app.close()


if __name__ == "__main__":
    if len(sys.argv) == 1:  # self-check: a view's own USD matrix has zero error; a 1 cm, 1 degree move reads back
        v = {"fx": 1000.0, "fy": 1000.0, "cx": 500.0, "cy": 400.0, "w": 1000, "h": 800,
             "T_world_from_cam": [[0, 0, 1, 1], [-1, 0, 0, 2], [0, -1, 0, 3], [0, 0, 0, 1]]}
        M = usd_camera(v)[1]
        assert max(pose_error(M, v)) < 1e-9
        a = np.radians(1.0)
        Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        M2 = M.copy(); M2[:3, :3] = Rz @ M[:3, :3]; M2[0, 3] += 0.01
        dt, dr = pose_error(M2, v)
        assert abs(dt - 0.01) < 1e-9 and abs(dr - 1.0) < 1e-6, (dt, dr)
        print("isaac_c34 self-check ok")
    else:
        main()
