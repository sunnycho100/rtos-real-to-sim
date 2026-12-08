"""Longest straight strip of given width inside delivery_area v0 free_floor (twin.json).
Usage: python free_strip.py TWIN_JSON [widths...]. Rasterises the free_floor cells at 0.25 m,
then for angles 0..175 step 5 deg slides a strip (width w, centreline sampled each 0.05 m)
and reports the longest run fully inside. Strip must have all samples across its width free."""
import json, sys, numpy as np
d = json.load(open(sys.argv[1])); ws = [float(x) for x in sys.argv[2:]] or [1.0, 1.5, 2.0]
rects = d["free_floor"]; res = 0.25
xs = np.array([[p[0] for p in r] for r in rects]); ys = np.array([[p[1] for p in r] for r in rects])
x0, y0 = xs.min(), ys.min(); nx = int(round((xs.max()-x0)/res)); ny = int(round((ys.max()-y0)/res))
g = np.zeros((ny, nx), bool)
for r in range(len(rects)):
    i0 = int(round((xs[r].min()-x0)/res)); i1 = int(round((xs[r].max()-x0)/res))
    j0 = int(round((ys[r].min()-y0)/res)); j1 = int(round((ys[r].max()-y0)/res))
    g[j0:j1, i0:i1] = True
print(f"cells {len(rects)}, area {g.sum()*res*res:.1f} m2, bbox x {x0:.2f}..{x0+nx*res:.2f}, y {y0:.2f}..{y0+ny*res:.2f}")
def free(px, py):
    i = np.floor((px-x0)/res).astype(int); j = np.floor((py-y0)/res).astype(int)
    ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
    out = np.zeros(px.shape, bool); out[ok] = g[j[ok], i[ok]]; return out
for w in ws:
    best = (0, None)
    offs = np.arange(-w/2, w/2+1e-9, 0.125)
    for ang in range(0, 180, 5):
        c, s = np.cos(np.radians(ang)), np.sin(np.radians(ang))
        # strip frame: u along, v across; scan origin grid
        L = max(nx, ny)*res*1.5
        u = np.arange(0, L, 0.05)
        for v0 in np.arange(-L/2, L/2, 0.125):
            ok = np.ones(u.shape, bool)
            for o in offs:
                v = v0 + o
                # rotate about the bbox centre
                cx, cy = x0+nx*res/2, y0+ny*res/2
                px = cx + (u-L/2)*c - v*s; py = cy + (u-L/2)*s + v*c
                ok &= free(px, py)
            if not ok.any(): continue
            e = np.diff(np.concatenate([[0], ok.astype(int), [0]]))
            st = np.where(e == 1)[0]; en = np.where(e == -1)[0]
            k = np.argmax(en-st); ln = (en[k]-st[k])*0.05
            if ln > best[0]:
                a = (cx + (u[st[k]]-L/2)*c - v0*s, cy + (u[st[k]]-L/2)*s + v0*c)
                best = (ln, (ang, a, ln))
    print(f"width {w} m: longest {best[0]:.2f} m, angle {best[1][0]} deg, start (x,y) = ({best[1][1][0]:.2f},{best[1][1][1]:.2f})")
