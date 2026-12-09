"""Pack a twin (docs/architecture-v2.md section 2.2) and write its metrics.

    python twin_pack.py ws30 STATION.usd SIDE_BY_SIDE_DIR ART_DIR TWIN_DIR EXP_DIR
    python twin_pack.py da COLLIDER.ply CALIB_DIR SCAN_DIR SPLAT.usdz SVC.json FRAME.json HELDOUT_DIR ART_DIR TWIN_DIR EXP_DIR
    python twin_pack.py topdown TWIN_DIR OUT.png                    collider from above, free_floor, holes

ws30: the authored CarDA WS30 station (ws30_station.py output, CarDA plant frame: z up, floor z = 0) becomes
visual.usd (the station file as is) and collider.ply (every visible Cube, Cylinder and Mesh prim as triangles,
large faces split to 0.25 m so the floor has vertices everywhere). free_floor is both walkways beside the belt,
minus 25 cm cells with anything 5 cm to 1.8 m above the floor.

Floor metrics and free floor come from twin_metrics.py (the eval part, kept apart so it can be sealed).
Writes ART_DIR/eval/metrics.json and EXP_DIR/metrics.json.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from twin_metrics import CELL, TOL, cell_polys, down_hits, floor_metrics, free_rects, inside, laser_free_floor, raycasting_scene  # noqa: E402

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def usd_mesh(usd_path, max_edge=0.25):
    """Visible Cube, Cylinder and Mesh prims as one triangle mesh in world coordinates."""
    import trimesh
    from pxr import Usd, UsdGeom
    stage = Usd.Stage.Open(usd_path)
    xc, parts = UsdGeom.XformCache(), []
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Gprim) or UsdGeom.Imageable(prim).ComputeVisibility() == UsdGeom.Tokens.invisible:
            continue
        kind = prim.GetTypeName()
        if kind == "Cube":
            m = trimesh.creation.box(extents=[UsdGeom.Cube(prim).GetSizeAttr().Get()] * 3)
        elif kind == "Cylinder":
            c = UsdGeom.Cylinder(prim)
            m = trimesh.creation.cylinder(c.GetRadiusAttr().Get(), c.GetHeightAttr().Get(), sections=24)
            axis = c.GetAxisAttr().Get()
            if axis != "Z":
                m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0] if axis == "X" else [1, 0, 0]))
        elif kind == "Mesh":
            g = UsdGeom.Mesh(prim)
            pts, counts, idx = (np.asarray(a.Get()) for a in (g.GetPointsAttr(), g.GetFaceVertexCountsAttr(),
                                                              g.GetFaceVertexIndicesAttr()))
            starts, faces = np.r_[0, np.cumsum(counts)[:-1]], []
            for s, n in zip(starts, counts):  # fan triangulation
                faces += [[idx[s], idx[s + i], idx[s + i + 1]] for i in range(1, n - 1)]
            m = trimesh.Trimesh(pts, faces, process=False)
        else:
            continue
        m.apply_transform(np.array(xc.GetLocalToWorldTransform(prim)).T)  # USD is row-vector
        parts.append(m)
    mesh = trimesh.util.concatenate(parts)
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=max_edge)
    return trimesh.Trimesh(v, f)


def git_commit():
    if os.environ.get("RTOS_COMMIT"):  # CHTC jobs run without the repo
        return os.environ["RTOS_COMMIT"]
    r = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)), "rev-parse", "--short", "HEAD"],
                       capture_output=True, text=True)
    return r.stdout.strip()


def ws30(usd, sbs_dir, art, tdir, exp):
    layout = json.load(open(os.path.join(os.path.dirname(usd), "layout.json")))
    os.makedirs(os.path.join(art, "eval"), exist_ok=True)
    mesh = usd_mesh(usd)
    mesh.export(os.path.join(art, "collider.ply"))
    shutil.copy(usd, os.path.join(art, "visual.usd"))
    for name in sorted(os.listdir(sbs_dir)):
        if name.startswith("side_by_side_") and name.endswith(".jpg"):
            shutil.copy(os.path.join(sbs_dir, name), os.path.join(art, "eval", name.replace(".0.jpg", ".jpg")))
    T = np.eye(4)
    scene = raycasting_scene(mesh)
    pf, cv = layout["platform"], layout["conveyor"]
    walk = [[0.5, 19.0, pf["y"][0] + 0.1, cv["edge_strips_y"][0][0] - 0.05],     # OUT-side walkway
            [0.5, 19.0, cv["edge_strips_y"][1][1] + 0.05, pf["y"][1] - 0.1]]     # IN-side walkway
    polys = free_rects(scene, walk, T)
    m = floor_metrics(scene, polys, T)
    metrics = dict(run_id=os.path.basename(exp.rstrip("/")), script="sim/sunny-scene-recon/colab/twin_pack.py",
                   commit=git_commit(), scene="ws30", split="free_floor", n_trials=1, seeds=[], **m)
    for p in (os.path.join(art, "eval", "metrics.json"), os.path.join(exp, "metrics.json")):
        json.dump(metrics, open(p, "w"), indent=1)
    v = mesh.vertices
    twin = {
        "schema": "rtos.twin/1", "scene": "ws30", "version": "v0", "created": "2026-12-08", "commit": metrics["commit"],
        "grade": "physics",
        "source": {"dataset": "CarDA WS30 cycle 003", "license": "CC BY 4.0", "n_images": 2, "poses": "given",
                   "n_registered": 2, "scan": False},
        "frame": {"up": "+Z", "units": "m", "floor_z": 0.0, "recon_frame": "carda_plant",
                  "T_twin_from_recon": T.tolist(), "scale_source": "charuco"},
        "appearance": {"kind": "authored_usd", "file": "visual.usd", "sha256": sha(os.path.join(art, "visual.usd")),
                       "trainer": None, "n_gaussians": None, "train_res_px": None},
        "collider": {"file": "collider.ply", "sha256": sha(os.path.join(art, "collider.ply")),
                     "method": "authored prims (ws30_station.py) as triangles, faces split to 0.25 m", "voxel_m": None,
                     "triangles": int(len(mesh.faces)), "prim": "/World/mesh", "frame": "recon"},
        "mujoco": None,
        "bbox_m": [v.min(0).round(3).tolist(), v.max(0).round(3).tolist()],
        "free_floor": polys,
        "validated_cameras": [],
        "metrics": {k: m[k] for k in ("collider_floor_holes", "floor_max_crack_m", "floor_z_median_err_m")},
        "known_issues": [
            "Authored geometry, not a reconstruction: boxes and cylinders sized from two fixed ZED 2 views.",
            "Heights were measured with Depth Anything V2 Metric Indoor Large (non-commercial); ws30/v1 swaps it for MoGe-2 or DA3 Metric-Large.",
            "The door carrier is frozen at its t = 0 pose; ws30_station.py moves it along the belt for clips.",
            "visual.usd is the station file with cameras CAMERA_IN30 and CAMERA_OUT30; the collider is not packed into it, load collider.ply as /World/mesh.",
            "Sizes the video does not show are guesses (layout.json says which)."],
        "licenses": [{"item": "CarDA dataset (video, calibration)", "license": "CC BY 4.0"},
                     {"item": "Depth Anything V2 Metric Indoor Large (heights in layout.json)", "license": "CC-BY-NC-4.0"},
                     {"item": "ws30_station.py, layout.json (ours)", "license": "none"}],
        "product_ok": False}
    os.makedirs(tdir, exist_ok=True)
    json.dump(twin, open(os.path.join(tdir, "twin.json"), "w"), indent=1)
    print(json.dumps(m), f"{len(polys)} free_floor cells, {len(mesh.faces)} triangles")


def level_T(mesh, calib):
    """Twin frame from the reconstruction frame: level_scene.level on the collider with the cameras' mean up."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import level_scene
    import score_robot as sr
    images = os.path.join(calib, "images.txt")
    cams = sr.camera_centres(images)
    up = -np.mean([r[1] for _, r, _ in sr.read_images(images)], 0)
    up /= np.linalg.norm(up)
    rot, t = level_scene.level(np.asarray(mesh.vertices), np.asarray(mesh.vertex_normals), cams, up)
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = rot, t
    return T, cams


def level(collider, calib, out_json):
    """Write {"frame": {"T_twin_from_recon": ...}} for floor_fill.py before the twin is packed."""
    import trimesh
    T, _ = level_T(trimesh.load(collider, force="mesh"), calib)
    json.dump({"frame": {"T_twin_from_recon": T.tolist()}}, open(out_json, "w"), indent=1)
    print("wrote", out_json)


def laser_floor(mesh, calib, scan_dir):
    """Level the collider, free floor from the ETH3D laser scan, sealed floor metrics on the collider."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import compare_eval
    from splat_vs_collider import load_scans
    T, cams = level_T(mesh, calib)
    rot, t = T[:3, :3], T[:3, 3]
    poses, intr = compare_eval.read_model(calib)
    names = sorted(poses)
    c2w_t = [T @ poses[n] for n in names]
    K_list = [(K[0, 0], K[1, 1], K[0, 2], K[1, 2], w, h) for K, w, h in (intr[n] for n in names)]
    L = load_scans(scan_dir)
    free, lo = laser_free_floor(L @ rot.T + t, cams @ rot.T + t, K_list, c2w_t)
    polys = cell_polys(free, lo, 0.25)
    return T, names, free, polys, floor_metrics(raycasting_scene(mesh), polys, T)


def floor(collider, calib, scan_dir, out_json):
    """Floor bars only, before the splat exists: the sealed floor_metrics and check_twin's floor height p95."""
    import trimesh
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here, os.path.join(here, "..", "..", "contracts")]
    from check_twin import floor_errors
    mesh = trimesh.load(collider, force="mesh")
    T, _, free, polys, m = laser_floor(mesh, calib, scan_dir)
    e = floor_errors(mesh.vertices @ T[:3, :3].T + T[:3, 3], polys)
    m.update(floor_height_p95_m=round(float(np.percentile(e, 95)), 4) if len(e) else None,
             free_floor_m2=round(float(free.sum()) * 0.0625, 2), faces=int(len(mesh.faces)))
    print(json.dumps(m))
    m.update(free_floor=polys, frame={"T_twin_from_recon": T.tolist()})  # so hole_widths.py and topdown read it like a twin.json
    json.dump(m, open(out_json, "w"), indent=1)


def da(collider, calib, scan_dir, usdz, svc_json, frame_json, heldout_dir, art, tdir, exp):
    """An ETH3D twin (env SCENE, default delivery_area): level the PatchMatch collider (COLMAP frame) with
    level_scene.level, free floor from the laser scan, floor metrics on the collider, the rest copied from the sealed or
    checked scripts' JSON."""
    import trimesh
    scene_name = os.environ.get("SCENE", "delivery_area")
    os.makedirs(os.path.join(art, "eval", "heldout"), exist_ok=True)
    shutil.copy(collider, os.path.join(art, "collider.ply"))
    shutil.copy(usdz, os.path.join(art, "splat.usdz"))
    mesh = trimesh.load(collider, force="mesh")
    T, names, free, polys, m = laser_floor(mesh, calib, scan_dir)
    rot, t = T[:3, :3], T[:3, 3]
    svc, frame = json.load(open(svc_json)), json.load(open(frame_json))
    held = json.load(open(os.path.join(heldout_dir, "heldout.json")))
    m.update({"collider_within_5cm_laser": round(svc["collider_within_5cm_laser"], 4),
              "splat_collider_gt10cm_share": round(svc["collider_nearer_10cm"] + svc["collider_farther_10cm"]
                                                   + svc["collider_missing"], 4),
              "splat_within_5cm_laser": round(svc["splat_within_5cm_laser"], 4),
              "median_splat_minus_laser_m": round(svc["median_splat_minus_laser_m"], 3),
              "median_collider_minus_laser_m": round(svc["median_collider_minus_laser_m"], 4),
              "frame_max_centre_err_m": round(frame["max_centre_err_m"], 6),
              "lpips_alex": round(held["mean"]["lpips"], 4), "psnr": round(held["mean"]["psnr"], 3),
              "ssim": round(held["mean"]["ssim"], 4), "heldout_views": held["n_views"],
              "free_floor_m2": round(float(free.sum()) * 0.0625, 2)})
    for name in os.listdir(heldout_dir):
        src = os.path.join(heldout_dir, name)
        if not os.path.isfile(src):  # the renderer leaves a render_tmp folder here
            continue
        if name.startswith("side_by_side_"):
            shutil.copy(src, os.path.join(art, "eval", name))
        elif name.startswith(("real_", "render_")) or name == "views.json":
            shutil.copy(src, os.path.join(art, "eval", "heldout", name))
    metrics = dict(run_id=os.path.basename(exp.rstrip("/")), script="sim/sunny-scene-recon/colab/twin_pack.py",
                   commit=git_commit(), scene=scene_name,
                   split=f"free_floor; {held['n_views']} held-out views; {len(names) - held['n_views']} training views",
                   n_trials=1, seeds=[], **m)
    os.makedirs(exp, exist_ok=True)
    for p in (os.path.join(art, "eval", "metrics.json"), os.path.join(exp, "metrics.json")):
        json.dump(metrics, open(p, "w"), indent=1)
    v = mesh.vertices @ rot.T + t
    keys = ("collider_floor_holes", "floor_max_crack_m", "floor_z_median_err_m", "collider_within_5cm_laser",
            "splat_collider_gt10cm_share", "frame_max_centre_err_m", "lpips_alex", "psnr", "ssim")
    twin = {
        "schema": "rtos.twin/1", "scene": scene_name, "version": os.environ.get("TWIN_VERSION", "v0"), "created": "2026-12-08",
        "commit": metrics["commit"], "grade": "physics",
        "source": {"dataset": f"ETH3D {scene_name} DSLR", "license": "CC BY-NC-SA 4.0", "n_images": len(names),
                   "poses": "given", "n_registered": len(names), "scan": True},
        "frame": {"up": "+Z", "units": "m", "floor_z": 0.0, "recon_frame": "colmap", "T_twin_from_recon": T.tolist(),
                  "scale_source": "dataset_metric"},
        "appearance": {"kind": "nurec_usdz", "file": "splat.usdz", "sha256": sha(os.path.join(art, "splat.usdz")),
                       "trainer": os.environ.get("GRUT_DESC", "3DGRUT bb203b1, 3DGUT MCMC, 30k steps, NuRec export with --no-transform --no-cameras"),
                       "n_gaussians": None, "train_res_px": 2069},
        "collider": {"file": "collider.ply", "sha256": sha(os.path.join(art, "collider.ply")),
                     "method": os.environ.get("COLLIDER_METHOD", "PatchMatch geometric depth (3200 px), TSDF 2 cm (Open3D 0.19), cracks filled from Poisson (fill_cracks.py)"),
                     "voxel_m": 0.02, "triangles": int(len(mesh.faces)), "prim": "/World/gauss/mesh", "frame": "recon"},  # where add_mesh_to_usdz composes it (manip)
        "mujoco": None,
        "bbox_m": [v.min(0).round(3).tolist(), v.max(0).round(3).tolist()],
        "free_floor": polys,
        "validated_cameras": [],
        "metrics": {k: m[k] for k in keys},
        "filled_floor": (lambda r: {"m2_capture": r["filled_m2_capture"], "m2_crack": r["filled_m2_crack"],
                                    "note": "floor the photos never saw, filled by floor_fill.py from the measured floor around it; see eval/fill_report.json"}
                         )(json.load(open(os.environ["FILL_REPORT"]))) if os.environ.get("FILL_REPORT") else None,
        "known_issues": [
            "The splat's depth sits behind real surfaces (median_splat_minus_laser_m in eval/metrics.json); the collider, not the splat, is the surface a robot touches.",
        ] + (["The roofed area has no laser ground, so free_floor leaves it out even where the collider has floor."]
             if scene_name == "delivery_area" else []) + [
            "free_floor holds only flat ground (laser floor within 1.5 cm of z = 0); real ground slopes elsewhere.",
            f"LPIPS is 3DGRUT's own render on the {held['n_views']} held-out photos; the Isaac Sim render of splat.usdz is scored in R2.",
            "ETH3D is CC BY-NC-SA: scoring and internal tests only, never customer material."],
        "licenses": [{"item": f"ETH3D {scene_name} images and laser scan", "license": "CC BY-NC-SA 4.0"},
                     {"item": "3DGRUT", "license": "Apache-2.0"}, {"item": "COLMAP", "license": "BSD-3-Clause"},
                     {"item": "Open3D 0.19", "license": "MIT"}],
        "product_ok": False}
    os.makedirs(tdir, exist_ok=True)
    json.dump(twin, open(os.path.join(tdir, "twin.json"), "w"), indent=1)
    print(json.dumps(m), f"{len(polys)} free_floor runs")


def topdown(tdir, out_png, art_root=None):
    """Evidence image: collider height seen from above (twin frame), free_floor outlined, its holes in red."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import trimesh
    t = json.load(open(os.path.join(tdir, "twin.json")))
    art_root = art_root or os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
        "~/rtos-artifacts"))
    mesh = trimesh.load(os.path.join(art_root, "twins", t["scene"], t["version"], t["collider"]["file"]), force="mesh")
    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    scene = raycasting_scene(mesh)
    (x0, y0, _), (x1, y1, _) = t["bbox_m"]
    cell = max(CELL, max(x1 - x0, y1 - y0) / 1500)
    gx, gy = np.meshgrid(np.arange(x0, x1, cell) + cell / 2, np.arange(y0, y1, cell) + cell / 2)
    z = down_hits(scene, np.c_[gx.ravel(), gy.ravel()], T, top=2.5).reshape(gx.shape)
    hole = inside(np.c_[gx.ravel(), gy.ravel()], t["free_floor"]).reshape(gx.shape) & (np.isnan(z) | (z < -TOL))
    fig, ax = plt.subplots(figsize=(12, 12 * (y1 - y0) / (x1 - x0) + 1), dpi=120)
    im = ax.imshow(np.clip(z, -0.2, 2.5), origin="lower", extent=(x0, x1, y0, y1), cmap="viridis")
    ax.imshow(np.ma.masked_where(~hole, hole), origin="lower", extent=(x0, x1, y0, y1), cmap="autumn", vmin=0, vmax=1)
    for p in t["free_floor"]:
        p = np.asarray(p + [p[0]])
        ax.plot(p[:, 0], p[:, 1], "w-", lw=0.6)
    m = t["metrics"]
    ax.set_title(f"{t['scene']} {t['version']} collider from above (height m), free_floor in white, holes in red: "
                 f"holes {m.get('collider_floor_holes')}, max crack {m.get('floor_max_crack_m')} m")
    fig.colorbar(im, ax=ax, shrink=0.6)
    fig.savefig(out_png, bbox_inches="tight")
    print("wrote", out_png)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(__doc__)
    elif sys.argv[1] == "ws30":
        ws30(*sys.argv[2:7])
    elif sys.argv[1] == "da":
        da(*sys.argv[2:12])
    elif sys.argv[1] == "floor":
        floor(*sys.argv[2:6])
    elif sys.argv[1] == "level":
        level(*sys.argv[2:5])
    elif sys.argv[1] == "topdown":
        topdown(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
