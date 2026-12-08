"""Is the splat in the same frame as the poses every other stage reads?

    python frame_check.py CKPT SPARSE_DIR [USDZ]     (3dgrut venv, from the 3dgrut repo root)
    python frame_check.py                            self-check (numpy only)

Every camera centre the 3DGRUT checkpoint trained with (train and held-out views) must lie within 1 mm of a camera
centre in SPARSE_DIR/images.txt, and the USDZ Volume's local-to-world must be rigid with last column (0, 0, 0, 1)
(a translation there is the transposed NuRec matrix). Prints one JSON line {"max_centre_err_m", "volume_rigid",
"n_views"} and exits 1 if either fails.
"""
import json
import sys

import numpy as np

TOL_M = 0.001


def centres_from_images_txt(path):
    """COLMAP images.txt -> (N, 3) camera centres. Image lines alternate with POINTS2D lines, which may be empty."""
    from scipy.spatial.transform import Rotation
    lines = [l for l in open(path).read().rstrip("\n").splitlines() if not l.startswith("#")]
    out = []
    for line in lines[::2]:
        qw, qx, qy, qz, tx, ty, tz = map(float, line.split()[1:8])
        R = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        out.append(-R.T @ np.array([tx, ty, tz]))
    return np.array(out)


def max_centre_err(ckpt_centres, ref_centres):
    from scipy.spatial import cKDTree
    return float(cKDTree(ref_centres).query(ckpt_centres)[0].max())


def rigid(m, atol=1e-6):
    """USD row-vector matrix: rigid iff last column is (0, 0, 0, 1) and the 3x3 is a rotation."""
    m = np.asarray(m, float)
    r = m[:3, :3]
    return bool(np.allclose(m[:, 3], [0, 0, 0, 1], atol=atol) and np.allclose(r @ r.T, np.eye(3), atol=1e-4))


def ckpt_centres(ckpt):
    import torch
    from threedgrut.render import Renderer
    import threedgrut.datasets as datasets
    renderer = Renderer.from_checkpoint(ckpt, "/tmp/frame_check", computes_extra_metrics=False)
    out = []
    for ds in datasets.make(name=renderer.conf.dataset.type, config=renderer.conf, ray_jitter=None):
        for batch in torch.utils.data.DataLoader(ds, batch_size=1, shuffle=False, num_workers=0):
            out.append(ds.get_gpu_batch_with_intrinsics(batch).T_to_world[0, :3, 3].cpu().numpy())
    return np.array(out)


def volume_matrix(usdz):
    from pxr import Usd, UsdGeom, UsdVol
    stage = Usd.Stage.Open(usdz)
    vol = next(p for p in stage.Traverse() if p.IsA(UsdVol.Volume))
    return np.array(UsdGeom.Xformable(vol).ComputeLocalToWorldTransform(Usd.TimeCode.Default()))


def main():
    ckpt, sparse = sys.argv[1:3]
    c = ckpt_centres(ckpt)
    err = max_centre_err(c, centres_from_images_txt(f"{sparse}/images.txt"))
    vr = rigid(volume_matrix(sys.argv[3])) if len(sys.argv) > 3 else None
    print(json.dumps({"max_centre_err_m": err, "volume_rigid": vr, "n_views": len(c)}))
    sys.exit(0 if err <= TOL_M and vr is not False else 1)


def selfcheck():
    import os
    import tempfile
    from scipy.spatial.transform import Rotation
    rng = np.random.default_rng(0)
    cs = rng.uniform(-5, 5, (10, 3))
    lines = ["# header"]
    for i, c in enumerate(cs):
        R = Rotation.random(random_state=i).as_matrix()
        q = Rotation.from_matrix(R).as_quat()
        t = -R @ c
        lines += [f"{i + 1} {q[3]} {q[0]} {q[1]} {q[2]} {t[0]} {t[1]} {t[2]} 1 img{i}.JPG", ""]
    p = os.path.join(tempfile.mkdtemp(), "images.txt")
    open(p, "w").write("\n".join(lines) + "\n")
    ref = centres_from_images_txt(p)
    assert np.allclose(ref, cs, atol=1e-9)
    assert max_centre_err(cs[::-1] + 1e-5, ref) <= TOL_M
    moved = cs.copy()
    moved[3, 0] += 0.002
    assert max_centre_err(moved, ref) > TOL_M, "a 2 mm shift must fail"
    m = np.eye(4)
    m[:3, :3] = Rotation.random(random_state=7).as_matrix()
    m[3, :3] = [1, 2, 3]  # USD row-vector translation: fine
    assert rigid(m)
    assert not rigid(m.T), "translation in the last column (transposed NuRec matrix) must fail"
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
