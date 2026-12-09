"""Load a recon twin package (docs/architecture-v2.md section 2.2) into a manipulation run, only through twin.json.

  load(twin_dir)                        twin.json plus resolved artifact paths, sha256 of every binary checked
  load(twin_dir, appearance=, collider=)  the same twin.json frame and free floor with another appearance or collider
                                        file (same recon frame), its sha256 recorded instead of checked
  place(twin, footprint, clearance)     T_twin_from_layout (4x4) putting a layout footprint inside free_floor
  add_to_stage(stage, twin, root)       Isaac Sim: reference the appearance, add the collider with collision on, no ground
  python sim/manip/load_twin.py twins/<scene>/<version>    print the placement for the T1 table layout

Layout frame: the T1 table layout of run_trials.py and isaac_t1.py (robot base at (0, 0), table top centre at (0.5, 0)).
"""
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))
# T1 footprint in the layout frame: the 1.2 by 0.8 m table (robot base sits on it)
T1_FOOTPRINT = [(-0.1, -0.4), (1.1, -0.4), (1.1, 0.4), (-0.1, 0.4)]


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(twin_dir, artifacts=ARTIFACTS, check_sha=True, appearance=None, collider=None):
    t = json.load(open(os.path.join(twin_dir, "twin.json")))
    adir = os.path.join(artifacts, "twins", t["scene"], t["version"])
    t["_dir"] = adir
    for key, override in (("appearance", appearance), ("collider", collider)):
        if override:  # predictivity runs: one frame and placement, the file swapped (sha256 recorded, nothing to check against)
            path = os.path.abspath(override)
            t[key].update(file=os.path.basename(path), sha256=_sha(path), override=True)
            if key == "appearance":
                t[key]["kind"] = "nurec_usdz" if path.endswith(".usdz") else "authored_usd"
        else:
            path = os.path.join(adir, t[key]["file"])
            if check_sha and _sha(path) != t[key]["sha256"]:
                raise ValueError(f"{key} {path} does not match twin.json sha256")
        t[key]["_path"] = path
    t["_T"] = np.array(t["frame"]["T_twin_from_recon"], float)
    return t


def _inside_any(pts, polys):
    out = np.zeros(len(pts), bool)
    for poly in polys:
        poly = np.asarray(poly, float)
        x, y = pts[:, 0], pts[:, 1]
        ins = np.zeros(len(pts), bool)
        for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, axis=0)):
            cross = (y1 > y) != (y2 > y)
            ins ^= cross & (x < x1 + (y - y1) * (x2 - x1) / np.where(y2 == y1, 1e-12, y2 - y1))
        out |= ins
    return out


def place(twin, footprint=T1_FOOTPRINT, clearance=0.3, step=0.1):
    """First grid pose (nearest the free_floor centre) where the footprint grown by clearance lies inside free_floor."""
    fp = np.asarray(footprint, float)
    lo, hi = fp.min(0) - clearance, fp.max(0) + clearance
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1e-9, 0.05), np.arange(lo[1], hi[1] + 1e-9, 0.05))
    samples = np.c_[gx.ravel(), gy.ravel()]
    polys = twin["free_floor"]
    allpts = np.concatenate([np.asarray(p, float) for p in polys])
    centre = allpts.mean(0)
    xs = np.arange(allpts[:, 0].min(), allpts[:, 0].max() + 1e-9, step)
    ys = np.arange(allpts[:, 1].min(), allpts[:, 1].max() + 1e-9, step)
    cands = sorted(((x, y) for x in xs for y in ys), key=lambda p: (p[0] - centre[0]) ** 2 + (p[1] - centre[1]) ** 2)
    for x, y in cands:
        for yaw in (0.0, np.pi / 2, np.pi, -np.pi / 2):
            c, s = np.cos(yaw), np.sin(yaw)
            pts = samples @ np.array([[c, s], [-s, c]]) + [x, y]
            if _inside_any(pts, polys).all():
                T = np.eye(4)
                T[:2, :2] = [[c, -s], [s, c]]
                T[:3, 3] = [x, y, twin["frame"]["floor_z"]]
                return T
    return None


def read_ply(path):
    """Binary little-endian triangle PLY: float or double vertex props (xyz first), uchar-count int or uint faces
    (trimesh writes float and int, Open3D double and uint)."""
    with open(path, "rb") as f:
        header, nv, nf, vprops, iform = [], 0, 0, [], "<i4"
        while True:
            line = f.readline().decode().strip()
            header.append(line)
            if line.startswith("element vertex"):
                nv, cur = int(line.split()[-1]), "v"
            elif line.startswith("element face"):
                nf, cur = int(line.split()[-1]), "f"
            elif line.startswith("property ") and cur == "v":
                vprops.append({"float": "<f4", "double": "<f8"}[line.split()[1]])
            elif line.startswith("property list") and cur == "f":
                assert line.split()[2] == "uchar", line
                iform = {"int": "<i4", "uint": "<u4"}[line.split()[3]]
            elif line == "end_header":
                break
        assert "format binary_little_endian 1.0" in header, "only binary little-endian PLY"
        vdt = np.dtype([(f"p{k}", t) for k, t in enumerate(vprops)])
        vr = np.frombuffer(f.read(nv * vdt.itemsize), vdt)
        v = np.stack([vr["p0"], vr["p1"], vr["p2"]], axis=1)
        faces = np.frombuffer(f.read(nf * 13), np.dtype([("n", "u1"), ("i", iform, 3)]))
    assert (faces["n"] == 3).all(), "triangles only"
    return v.astype(float), faces["i"].astype(np.int32)


def add_to_stage(stage, twin, root="/World/twin"):
    """Reference the appearance and add the collider (collision on, not rendered), both under one transform."""
    from pxr import Gf, UsdGeom, UsdPhysics, Vt
    xf = UsdGeom.Xform.Define(stage, root)
    xf.AddTransformOp().Set(Gf.Matrix4d(*twin["_T"].T.flatten().tolist()))  # USD row vectors
    app = stage.DefinePrim(f"{root}/appearance")
    app.GetReferences().AddReference(twin["appearance"]["_path"])
    if twin["appearance"]["kind"] == "nurec_usdz" and not twin["collider"].get("override"):  # collider packed in the USDZ: the first Mesh at or under a prim named mesh
        from pxr import Usd  # (delivery_area v0 nests it at /World/gauss/mesh, ws30 at /World/mesh)
        mesh_prim = next((p for p in Usd.PrimRange(stage.GetPrimAtPath(f"{root}/appearance"))
                          if p.IsA(UsdGeom.Mesh) and "/mesh" in str(p.GetPath())), None)
        if mesh_prim is None:
            raise ValueError(f"no collider Mesh under a prim named mesh in {twin['appearance']['_path']}")
    else:
        v, f = read_ply(twin["collider"]["_path"])
        mesh = UsdGeom.Mesh.Define(stage, f"{root}/mesh")
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(v.astype(np.float32)))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(f), 3, np.int32)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(f.ravel()))
        mesh.CreatePurposeAttr(UsdGeom.Tokens.guide)  # collision only; the appearance is what cameras see
        mesh_prim = mesh.GetPrim()
    UsdPhysics.CollisionAPI.Apply(mesh_prim)
    UsdPhysics.MeshCollisionAPI.Apply(mesh_prim).CreateApproximationAttr("none")
    return mesh_prim.GetPath()


def _selfcheck():
    twin = {"frame": {"floor_z": 0.0}, "free_floor": [[[0, 0], [3, 0], [3, 2], [0, 2]]]}
    T = place(twin)
    assert T is not None
    fp = np.c_[np.asarray(T1_FOOTPRINT), np.zeros(4), np.ones(4)] @ T.T
    assert _inside_any(fp[:, :2], twin["free_floor"]).all()
    assert place({"frame": {"floor_z": 0.0}, "free_floor": [[[0, 0], [1, 0], [1, 1], [0, 1]]]}) is None  # too small
    narrow = {"frame": {"floor_z": 0.0}, "free_floor": [[[0, 0], [0.9, 0], [0.9, 3], [0, 3]]]}  # fits only turned 90 deg
    T = place(narrow, clearance=0.0)
    assert T is not None and abs(T[0, 0]) < 1e-9, T
    import tempfile
    with tempfile.TemporaryDirectory() as d:  # overrides keep the frame, swap the file, record its sha256
        os.makedirs(os.path.join(d, "twins", "s", "v"))
        for n in ("a.usd", "c.ply"):
            open(os.path.join(d, "twins", "s", "v", n), "w").write(n)
        open(os.path.join(d, "c2.ply"), "w").write("other")
        json.dump({"scene": "s", "version": "v", "frame": {"T_twin_from_recon": np.eye(4).tolist()},
                   "appearance": {"kind": "authored_usd", "file": "a.usd", "sha256": _sha(os.path.join(d, "twins/s/v/a.usd"))},
                   "collider": {"file": "c.ply", "sha256": "stale"}}, open(os.path.join(d, "twin.json"), "w"))
        try:
            load(d, artifacts=d)
            raise AssertionError("stale sha256 accepted")
        except ValueError:
            pass
        t = load(d, artifacts=d, collider=os.path.join(d, "c2.ply"))
        assert t["collider"]["override"] and t["collider"]["sha256"] == _sha(os.path.join(d, "c2.ply"))
        assert t["appearance"]["_path"].endswith("a.usd") and "override" not in t["appearance"]
        for vt, it, vfmt, ifmt in (("float", "int", "<f4", "<i4"), ("double", "uint", "<f8", "<u4")):  # trimesh, Open3D
            pth = os.path.join(d, f"{vt}.ply")
            with open(pth, "wb") as f:
                f.write((f"ply\nformat binary_little_endian 1.0\nelement vertex 3\nproperty {vt} x\nproperty {vt} y\n"
                         f"property {vt} z\nelement face 1\nproperty list uchar {it} vertex_indices\nend_header\n").encode())
                f.write(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], vfmt).tobytes())
                f.write(np.array([3], "u1").tobytes() + np.array([0, 1, 2], ifmt).tobytes())
            v, fc = read_ply(pth)
            assert v.shape == (3, 3) and v[1, 0] == 1.0 and fc.tolist() == [[0, 1, 2]], (vt, v, fc)
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _selfcheck()
    else:
        t = load(sys.argv[1])
        v, f = read_ply(t["collider"]["_path"])
        print(f"collider {len(v)} vertices, {len(f)} triangles; sha256 ok")
        T = place(t)
        print("T1 placement T_twin_from_layout:", None if T is None else np.round(T, 3).tolist())
