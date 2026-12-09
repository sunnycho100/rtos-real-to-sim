"""Write simple_trainer_2dgs_prior.py next to gsplat's simple_trainer_2dgs.py (gsplat 512d366): adds --prior_loss,
DN-Splatter-style monocular prior losses from MoGe-2 (MIT) on the 2DGS trainer.

  python patch_trainer.py $GSPLAT_EXAMPLES

Prior per training view, built once before training: MoGe-2 depth and normals at the training resolution with the
view's own focal length, depth scaled to metric by the median ratio to that view's SfM points (camera z), normals
rotated to world (gsplat's 2DGS normals and depth_to_normal are world frame). Losses (DN-Splatter, Turkulainen et al.):
  depth:  mean over prior-valid pixels of exp(-|grad I|) * log(1 + |ED - D_prior|)      (ED = rendered expected z-depth)
  normal: mean over prior-valid pixels of 1 - |n_render . n_prior|                       (sign-free)
A self-check prints the median |cos| between the prior normals and normals from the prior's own depth; it picks the
MoGe normal frame (OpenCV or OpenGL) that agrees, and fails loudly if neither does.
"""
import shutil
import sys
from pathlib import Path

ex = Path(sys.argv[1])
s = (ex / "simple_trainer_2dgs.py").read_text()


def sub(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)


sub("    # Distortion loss. (experimental)\n",
    "    # Monocular prior losses from MoGe-2 (rnd patch)\n    prior_loss: bool = False\n"
    "    prior_depth_lambda: float = 0.2\n    prior_normal_lambda: float = 0.1\n"
    "    prior_dir: str = \"\"  # precomputed depth (<stem>.npz, key depth); normals then come from that depth\n"
    "    # Multi-view geometric consistency (PGSR paper Eqs. 7-10, written from the paper; rnd card 14)\n"
    "    mv_geo_loss: bool = False\n    mv_geo_lambda: float = 0.03\n    mv_start_iter: int = 2000\n"
    "    # Multi-view photometric NCC (PGSR paper Eq. 11; rnd card 15), gated by the geometric weight\n"
    "    mv_photo_loss: bool = False\n    mv_photo_lambda: float = 0.15\n    mv_photo_samples: int = 8192\n"
    "    mv_photo_detach_opacity: bool = False  # card 16: photometric term sees a render with opacities detached\n"
    "    mv_photo_half2: int = 0  # card 18: second NCC patch half-width (2 = 5x5), loss averaged with the 7x7 term; 0 = off\n\n    # Distortion loss. (experimental)\n")

sub("    def train(self):\n", '''    def build_priors(self):
        from moge.model.v2 import MoGeModel
        from gsplat.utils import depth_to_normal
        dev = self.device
        pdir = self.cfg.prior_dir
        model = None if pdir else MoGeModel.from_pretrained("Ruicheng/moge-2-vitl-normal").to(dev).eval()
        p, out, scales, agree = self.parser, {}, [], {"opencv": [], "opengl": []}
        for i in range(len(self.trainset)):
            d = self.trainset[i]
            img = d["image"].float().to(dev) / 255.0
            h, w = img.shape[:2]
            K = d["K"].numpy()
            fov_x = math.degrees(2 * math.atan(w / (2 * K[0, 0])))
            if pdir:  # precomputed depth (DA3), resized to the training resolution; normals derived from it below
                stem = os.path.splitext(os.path.basename(self.parser.image_names[self.trainset.indices[i]]))[0]
                raw = torch.tensor(np.load(os.path.join(pdir, stem + ".npz"))["depth"].astype(np.float32), device=dev)
                dep = F.interpolate(raw[None, None], size=(h, w), mode="bilinear", align_corners=False)[0, 0]
                msk = torch.isfinite(dep) & (dep > 0)
                msk[:2], msk[-2:], msk[:, :2], msk[:, -2:] = False, False, False, False  # depth_to_normal pads borders with 0
                nrm = None
            else:
                with torch.no_grad():
                    r = model.infer(img.permute(2, 0, 1), fov_x=fov_x)
                dep, nrm = r["depth"].float(), r["normal"].float()
                msk = r["mask"].bool() & torch.isfinite(dep) & (dep > 0)
            c2w = d["camtoworld"].numpy()
            w2c = np.linalg.inv(c2w)
            name = p.image_names[self.trainset.indices[i]]
            pts = p.points[p.point_indices[name]]
            pc = pts @ w2c[:3, :3].T + w2c[:3, 3]
            u = np.floor(pc[:, 0] / pc[:, 2] * K[0, 0] + K[0, 2]).astype(int)
            v = np.floor(pc[:, 1] / pc[:, 2] * K[1, 1] + K[1, 2]).astype(int)
            ok = (pc[:, 2] > 0) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
            dm, mm = dep.cpu().numpy(), msk.cpu().numpy()
            ok[ok] &= mm[v[ok], u[ok]]
            s = float(np.median(pc[ok, 2] / dm[v[ok], u[ok]]))
            dep = dep * s
            R = torch.tensor(c2w[:3, :3], dtype=torch.float32, device=dev)
            c2w_t = torch.tensor(c2w, dtype=torch.float32, device=dev)
            Kt = torch.tensor(K, dtype=torch.float32, device=dev)
            n_dep = depth_to_normal(dep[..., None], c2w_t, Kt)  # world
            if nrm is None:  # no normal head: the prior normal is the normal of the prior depth, already world frame
                cand = {"opencv": n_dep[0] if n_dep.dim() == 4 else n_dep, "opengl": n_dep[0] if n_dep.dim() == 4 else n_dep}
            else:
                cand = {"opencv": nrm @ R.T, "opengl": (nrm * torch.tensor([1.0, -1.0, -1.0], device=dev)) @ R.T}
            inner = msk.clone()
            inner[:2], inner[-2:], inner[:, :2], inner[:, -2:] = False, False, False, False
            nd = n_dep[0] if n_dep.dim() == 4 else n_dep
            for k, nw in cand.items():
                cs = (nw * nd).sum(-1).abs()[inner]; agree[k].append(float(cs[torch.isfinite(cs)].median()))  # card 19: terrace has NaN normals at the mask edge
            out[i] = [dep, cand, msk]
            scales.append(s)
            print(f"prior view {i} {name} scale {s:.3f} sfm pts {int(ok.sum())} valid {float(msk.float().mean()):.2f}", flush=True)
        frame = max(agree, key=lambda k: np.median(agree[k]))
        a = float(np.median(agree[frame]))
        print(f"PRIOR_SELFCHECK normal frame {frame}: median |cos| vs normals from prior depth {a:.3f} "
              f"(other {float(np.median(agree['opengl' if frame == 'opencv' else 'opencv'])):.3f}); "
              f"scale median {np.median(scales):.3f} min {min(scales):.3f} max {max(scales):.3f}", flush=True)
        assert a > 0.6, "prior normals do not agree with prior depth in either frame"
        for i in out:
            out[i][1] = out[i][1][frame]
        del model
        torch.cuda.empty_cache()
        self.prior_check = {"prior": "precomputed:" + pdir if pdir else "moge-2-vitl-normal", "normal_frame": frame, "normal_depth_agree": a, "scale_median": float(np.median(scales))}
        return out

    def train(self):
''')

sub("        # Training loop.\n",
    "        priors = self.build_priors() if cfg.prior_loss else None\n"
    "        if priors is not None:\n"
    "            json.dump(self.prior_check, open(f\"{cfg.result_dir}/prior_check.json\", \"w\"))\n"
    "        if cfg.mv_geo_loss or cfg.mv_photo_loss:\n"
    "            from mv_geo import mv_geo_loss, mv_photo_loss, neighbours\n"
    "            mv_gray = [self.trainset[i][\"image\"].float().mean(-1).to(device) / 255.0 for i in range(len(self.trainset))] if cfg.mv_photo_loss else None\n"
    "            mv_cams = [(lambda d: (d[\"camtoworld\"].to(device), d[\"K\"].to(device), d[\"image\"].shape[0], d[\"image\"].shape[1]))(self.trainset[i]) for i in range(len(self.trainset))]\n"
    "            mv_nb, mv_fallback = neighbours(torch.stack([c[0] for c in mv_cams]))\n"
    "            mv_log = {\"neighbour_counts\": [len(n) for n in mv_nb], \"fallback_views\": mv_fallback, \"steps\": []}\n"
    "            print(\"MV_NEIGHBOURS\", mv_log, flush=True)\n\n        # Training loop.\n")

sub('render_mode="RGB+ED" if cfg.depth_loss else "RGB+D",',
    'render_mode="RGB+ED" if (cfg.depth_loss or cfg.prior_loss) else "RGB+D",')

sub("            if renders.shape[-1] == 4:\n",
    "            normals_r = normals  # [1, H, W, 3] world, before the normal-consistency block reshapes it\n"
    "            if renders.shape[-1] == 4:\n")

sub("            loss.backward()\n", '''            if cfg.prior_loss:
                pd, pn, pm = priors[int(image_ids[0])]
                gray = pixels[0].mean(-1)
                g = torch.zeros_like(gray)
                g[:, :-1] += (gray[:, 1:] - gray[:, :-1]).abs()
                g[:-1, :] += (gray[1:, :] - gray[:-1, :]).abs()
                ed = depths[0, ..., 0]
                pdl = (torch.exp(-g) * torch.log1p((ed - pd).abs()))[pm].mean()
                pnl = (1 - (normals_r[0] * pn).sum(-1).abs())[pm].mean()
                loss += cfg.prior_depth_lambda * pdl + cfg.prior_normal_lambda * pnl

            if (cfg.mv_geo_loss or cfg.mv_photo_loss) and step >= cfg.mv_start_iter:
                i_r = int(image_ids[0])
                j = mv_nb[i_r][int(torch.randint(len(mv_nb[i_r]), (1,)))]
                c2w_n, K_n, hn, wn = mv_cams[j]
                with torch.set_grad_enabled(cfg.mv_geo_loss):  # photometric-only runs use the neighbour just for the detached gate
                    rn = self.stage.render(self.scene.id, camtoworlds=c2w_n[None], Ks=K_n[None], width=wn, height=hn,
                                           sh_degree=sh_degree_to_use, near_plane=cfg.near_plane, far_plane=cfg.far_plane,
                                           image_ids=torch.tensor([j], device=device), render_mode="RGB+ED", distloss=False)
                mvl, mvs, mvw = mv_geo_loss(depths[0, ..., 0], alphas[0, ..., 0], Ks[0], camtoworlds[0],
                                            rn[0][0, ..., 3], rn[1][0, ..., 0], K_n, c2w_n, with_weight=True)
                if cfg.mv_geo_loss:
                    loss += cfg.mv_geo_lambda * mvl
                if cfg.mv_photo_loss:
                    pdep, pnrm = depths[0, ..., 0], normals_r[0]
                    if cfg.mv_photo_detach_opacity:  # card 15 emptied regions through opacity; make the term move surfels instead
                        sp = {k: (v.detach() if k == "opacities" else v) for k, v in self.splats.items()}
                        rd = self.rasterize_splats(camtoworlds=camtoworlds, Ks=Ks, width=width, height=height, splats=sp,
                                                   sh_degree=sh_degree_to_use, near_plane=cfg.near_plane, far_plane=cfg.far_plane,
                                                   image_ids=image_ids, render_mode="RGB+ED")
                        pdep, pnrm = rd[0][0, ..., 3], rd[2][0]
                    mpl, mps = mv_photo_loss(mv_gray[i_r], mv_gray[j], pdep, pnrm, mvw, Ks[0],
                                             camtoworlds[0], K_n, c2w_n, n_samples=cfg.mv_photo_samples)
                    if cfg.mv_photo_half2 > 0:  # card 18: second, smaller patch scale; the two NCC losses are averaged
                        mpl2, mps2 = mv_photo_loss(mv_gray[i_r], mv_gray[j], pdep, pnrm, mvw, Ks[0], camtoworlds[0], K_n, c2w_n,
                                                   n_samples=cfg.mv_photo_samples, half=cfg.mv_photo_half2)
                        mpl = 0.5 * (mpl + mpl2)
                        mps = {**mps, "ncc_mean_small": mps2["ncc_mean"]}
                    loss += cfg.mv_photo_lambda * mpl
                    mvs = {**mvs, "photo_loss": float(mpl), **mps}
                if (step - cfg.mv_start_iter) % 250 == 0:  # first mv step, then every 250
                    mv_log["steps"].append({"step": step, "loss": float(mvl), **mvs})
                    json.dump(mv_log, open(f"{cfg.result_dir}/mv_check.json", "w"))

            loss.backward()
''')

(ex / "simple_trainer_2dgs_prior.py").write_text(s)
shutil.copy(Path(__file__).with_name("mv_geo.py"), ex / "mv_geo.py")
print("WROTE", ex / "simple_trainer_2dgs_prior.py")
