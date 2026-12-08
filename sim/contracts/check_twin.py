"""Acceptance check for a twin package (docs/architecture-v2.md section 2.2).

  python sim/contracts/check_twin.py twins/<scene>/<version>   prints ok, or the problems and exits 1
  python sim/contracts/check_twin.py                           self-check

twin.json lives in git; its binaries live in $RTOS_ARTIFACTS/twins/<scene>/<version>/.
"""
import glob
import hashlib
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))
FIELDS = ("schema", "scene", "version", "grade", "source", "frame", "appearance", "collider",
          "bbox_m", "free_floor", "validated_cameras", "metrics", "licenses", "product_ok")
NC_WORDS = ("NC", "non-commercial", "noncommercial")
# (metric, physics bar, photoreal bar, "max" or "min"); None = reported only
BARS = [("collider_floor_holes", 0.05, 0.05, "max"),
        ("floor_max_crack_m", 0.03, 0.03, "max"),
        ("collider_within_5cm_laser", 0.75, 0.85, "min"),
        ("frame_max_centre_err_m", 0.001, 0.001, "max"),
        ("lpips_alex", None, 0.20, "max"),
        ("splat_collider_gt10cm_share", None, 0.20, "max")]


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _inside(pts, poly):
    """Even-odd point in polygon for an (N, 2) array."""
    poly = np.asarray(poly, float)
    x, y = pts[:, 0], pts[:, 1]
    inside = np.zeros(len(pts), bool)
    for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, axis=0)):
        cross = (y1 > y) != (y2 > y)
        xint = x1 + (y - y1) * (x2 - x1) / np.where(y2 == y1, 1e-12, y2 - y1)
        inside ^= cross & (x < xint)
    return inside


def floor_errors(vertices, free_floor, cell=0.25, band=0.3):
    """Walking-surface height per cell over the free floor (90th percentile vertex z, so a thick slab reads its top);
    returns |z| of each cell that has floor vertices."""
    v = vertices[np.abs(vertices[:, 2]) < band]
    keep = np.zeros(len(v), bool)
    for poly in free_floor:
        keep |= _inside(v[:, :2], poly)
    v = v[keep]
    if not len(v):
        return np.array([])
    keys = np.floor(v[:, :2] / cell).astype(np.int64)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    return np.array([abs(np.percentile(v[inv.ravel() == i, 2], 90)) for i in range(inv.max() + 1)])


def check(twin_dir, root=ROOT, artifacts=ARTIFACTS):
    import trimesh
    tdir = twin_dir if os.path.isabs(twin_dir) else os.path.join(root, twin_dir)
    with open(os.path.join(tdir, "twin.json")) as f:
        t = json.load(f)
    out = [f"missing field {k}" for k in FIELDS if k not in t]
    if out:
        return out
    if t["schema"] != "rtos.twin/1":
        out.append(f"schema is {t['schema']!r}, want 'rtos.twin/1'")
    if t["grade"] not in ("physics", "photoreal"):
        return out + [f"grade {t['grade']!r} must be physics or photoreal"]
    adir = os.path.join(artifacts, "twins", t["scene"], t["version"])
    for part in ("appearance", "collider"):
        p = os.path.join(adir, t[part]["file"])
        if not os.path.isfile(p):
            out.append(f"{part} file missing: {p}")
        elif _sha(p) != t[part]["sha256"]:
            out.append(f"{part} sha256 does not match {t[part]['file']}")
    if out:
        return out

    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    mesh = trimesh.load(os.path.join(adir, t["collider"]["file"]), force="mesh")
    v = mesh.vertices @ T[:3, :3].T + T[:3, 3]
    lo, hi = np.asarray(t["bbox_m"], float)
    if np.abs(v.min(0) - lo).max() > 0.02 or np.abs(v.max(0) - hi).max() > 0.02:
        out.append(f"collider bbox {v.min(0).round(3).tolist()} {v.max(0).round(3).tolist()} != bbox_m {t['bbox_m']}")
    err = floor_errors(v, t["free_floor"])
    if not len(err):
        out.append("no collider floor found over free_floor")
    elif np.percentile(err, 95) > 0.02:
        out.append(f"floor not at z=0 over free_floor: 95th percentile {np.percentile(err, 95):.3f} m")

    mpath = os.path.join(adir, "eval", "metrics.json")
    metrics = json.load(open(mpath)) if os.path.isfile(mpath) else {}
    if not metrics:
        out.append("eval/metrics.json missing")
    has_scan = bool(t["source"].get("scan"))
    is_splat = t["appearance"].get("kind") == "nurec_usdz"
    for name, phys, photo, kind in BARS:
        bar = photo if t["grade"] == "photoreal" else phys
        if name == "collider_within_5cm_laser" and not has_scan:
            continue
        if name == "frame_max_centre_err_m" and not is_splat:
            continue
        if name in ("lpips_alex", "splat_collider_gt10cm_share") and not is_splat:
            continue
        val = metrics.get(name)
        if val is None:
            out.append(f"metric {name} not reported")
        elif bar is not None and (val > bar if kind == "max" else val < bar):
            out.append(f"{name} = {val} misses the {t['grade']} bar ({'at most' if kind == 'max' else 'at least'} {bar})")
        if metrics and t["metrics"].get(name) != metrics.get(name):
            out.append(f"twin.json metrics.{name} differs from eval/metrics.json")

    sides = glob.glob(os.path.join(adir, "eval", "side_by_side_*.jpg"))
    if not sides:
        out.append("no eval/side_by_side_*.jpg")
    if t["grade"] == "photoreal":
        if not t["validated_cameras"]:
            out.append("photoreal twin with no validated_cameras")
        for cam in t["validated_cameras"]:
            if not os.path.exists(os.path.join(adir, cam.get("evidence", ""))):
                out.append(f"camera {cam.get('name')} has no side-by-side evidence")
    nc = any(any(w.lower() in str(r.get("license", "")).lower() for w in NC_WORDS) for r in t["licenses"])
    if t["product_ok"] and nc:
        out.append("product_ok is true but a license row is non-commercial")
    return out


def _selfcheck():
    import tempfile
    import trimesh
    root, art = tempfile.mkdtemp(), tempfile.mkdtemp()
    adir = os.path.join(art, "twins", "demo", "v0")
    os.makedirs(os.path.join(adir, "eval"))
    # recon frame: floor at z=1.5 and Y up would be wrong; here floor sits at z=0.4, T lowers it
    floor = trimesh.creation.box(extents=(4, 4, 0.1))
    floor.apply_translation((0, 0, 0.4 - 0.05))
    floor = floor.subdivide().subdivide().subdivide()
    floor.export(os.path.join(adir, "collider.ply"))
    open(os.path.join(adir, "splat.usdz"), "wb").write(b"usdz")
    open(os.path.join(adir, "eval", "side_by_side_ext.jpg"), "wb").write(b"j")
    metrics = {"collider_floor_holes": 0.01, "floor_max_crack_m": 0.02, "collider_within_5cm_laser": 0.88,
               "frame_max_centre_err_m": 0.0004, "lpips_alex": 0.36, "splat_collider_gt10cm_share": 0.69}
    json.dump(metrics, open(os.path.join(adir, "eval", "metrics.json"), "w"))
    T = np.eye(4)
    T[2, 3] = -0.4
    twin = {"schema": "rtos.twin/1", "scene": "demo", "version": "v0", "grade": "physics",
            "source": {"dataset": "eth3d", "license": "CC BY-NC-SA 4.0", "scan": True},
            "frame": {"up": "+Z", "units": "m", "floor_z": 0.0, "T_twin_from_recon": T.tolist()},
            "appearance": {"kind": "nurec_usdz", "file": "splat.usdz", "sha256": _sha(os.path.join(adir, "splat.usdz"))},
            "collider": {"file": "collider.ply", "sha256": _sha(os.path.join(adir, "collider.ply"))},
            "bbox_m": [[-2, -2, -0.1], [2, 2, 0.0]], "free_floor": [[[-1, -1], [1, -1], [1, 1], [-1, 1]]],
            "validated_cameras": [], "metrics": metrics,
            "licenses": [{"item": "ETH3D", "license": "CC BY-NC-SA 4.0"}], "product_ok": False}
    tdir = os.path.join(root, "twins", "demo", "v0")
    os.makedirs(tdir)
    w = lambda obj: json.dump(obj, open(os.path.join(tdir, "twin.json"), "w"))
    w(twin)
    assert check(tdir, root, art) == [], check(tdir, root, art)
    w(dict(twin, grade="photoreal"))
    probs = check(tdir, root, art)
    assert any("lpips_alex = 0.36 misses" in p for p in probs) and any("no validated_cameras" in p for p in probs)
    w(dict(twin, product_ok=True))
    assert any("product_ok" in p for p in check(tdir, root, art))
    T2 = np.eye(4)  # forgot to level the floor
    w(dict(twin, frame=dict(twin["frame"], T_twin_from_recon=T2.tolist())))
    assert any("bbox" in p for p in check(tdir, root, art))
    open(os.path.join(adir, "splat.usdz"), "wb").write(b"changed")
    w(twin)
    assert any("sha256" in p for p in check(tdir, root, art))
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _selfcheck()
    else:
        problems = check(sys.argv[1])
        print("ok" if not problems else "\n".join(problems))
        sys.exit(1 if problems else 0)
