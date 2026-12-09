"""Free check for card 20261208-05: does the trajectory log given to the Tanks and Temples toolbox pair camera i with
GT camera i? run.py's trajectory_alignment pairs the two logs by index, so a count or order shift would break the
first alignment. Compares GT <scene>_COLMAP_SfM.log, GOF's regenerated log and GOF's sparse/0/images.bin (the poses
tnt.sh reconstructed from) by file name. Usage: tnt_order_check.py GT_LOG GOF_LOG IMAGES_BIN"""
import struct, numpy as np, sys
def logread(p):
    L = open(p).read().split("\n"); out = []
    for i in range(0, len(L) - 4, 5):
        h = L[i].split()
        if len(h) < 3: continue
        out.append((list(map(int, h)), np.array([list(map(float, L[i+k].split())) for k in range(1, 5)])))
    return out
def images_bin(p):
    f = open(p, "rb"); n = struct.unpack("<Q", f.read(8))[0]; ims = {}
    for _ in range(n):
        iid, = struct.unpack("<i", f.read(4)); q = struct.unpack("<4d", f.read(32)); t = struct.unpack("<3d", f.read(24)); cid, = struct.unpack("<i", f.read(4))
        name = b""
        while (c := f.read(1)) != b"\0": name += c
        k, = struct.unpack("<Q", f.read(8)); f.seek(24 * k, 1)
        w, x, y, z = q
        R = np.array([[1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)], [2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)], [2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]])
        ims[name.decode()] = (iid, -R.T @ np.array(t), R)
    return ims
gt, gof, ims = logread(sys.argv[1]), logread(sys.argv[2]), images_bin(sys.argv[3])
print("entries gt", len(gt), "gof", len(gof), "images.bin", len(ims))
print("gt headers first/last", gt[0][0], gt[-1][0], "gof", gof[0][0], gof[-1][0])
print("gt header ids contiguous", [h[0] for h, _ in gt] == list(range(len(gt))), "gof", [h[0] for h, _ in gof] == list(range(len(gof))))
names = sorted(ims); print("names first/last", names[:3], names[-3:], "ids sorted by name == 1..n", [ims[n][0] for n in names] == list(range(1, len(names) + 1)))
C_gof = np.array([m[:3, 3] for _, m in gof]); C_gt = np.array([m[:3, 3] for _, m in gt]); C_im = np.array([ims[n][1] for n in names])
print("gof log centre vs images.bin centre (by sorted name), max abs diff", np.abs(C_gof - C_im).max())
for nm, order in (("by name", names), ("by image id", sorted(ims, key=lambda n: ims[n][0]))):
    C = np.array([ims[n][1] for n in order]); print(nm, "max diff to gof log", np.abs(C_gof - C).max())
def umeyama(A, B):  # B ~ s R A + t
    ma, mb = A.mean(0), B.mean(0); a, b = A - ma, B - mb; U, S, Vt = np.linalg.svd(b.T @ a / len(A)); D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt; s = (S * np.diag(D)).sum() / a.var(0).sum(); return s, R, mb - s * R @ ma
s, R, t = umeyama(C_gof, C_gt); res = np.linalg.norm((s * (R @ C_gof.T)).T + t - C_gt, axis=1)
print(f"index pairing gof->gt: scale {s:.4f} residual median {np.median(res):.4f} p90 {np.percentile(res, 90):.4f} max {res.max():.4f}")
for sh in (-2, -1, 1, 2):
    A = C_gof[max(0, sh):len(C_gof) + min(0, sh)]; B = C_gt[max(0, -sh):len(C_gt) + min(0, -sh)]
    s2, R2, t2 = umeyama(A, B); r2 = np.linalg.norm((s2 * (R2 @ A.T)).T + t2 - B, axis=1); print(f"shift {sh:+d}: residual median {np.median(r2):.4f}")
Ca = (s * (R @ C_gof.T)).T + t; nn = np.array([np.argmin(np.linalg.norm(C_gt - c, axis=1)) for c in Ca])
print("nearest gt index == own index for", (nn == np.arange(len(nn))).sum(), "of", len(nn), "; gt camera spacing median", np.median(np.linalg.norm(np.diff(C_gt, axis=0), axis=1)))
# rotation agreement under the same similarity
ang = [np.degrees(np.arccos(np.clip((np.trace((R @ m[:3, :3]).T @ g[:3, :3]) - 1) / 2, -1, 1))) for (_, m), (_, g) in zip(gof, gt)]
print("rotation diff deg median", np.median(ang), "max", np.max(ang))
