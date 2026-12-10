"""3DGRUT native render of the held-out views, scored with the sealed scorer, plus the poses for other renderers.

    python grut_heldout.py CKPT OUT [OUT_METRICS.json]     (3dgrut venv, from the 3dgrut repo root)

For every view in the checkpoint's held-out split (every 8th photo), at the training resolution: OUT/real_<i>.png
(the photo as 3DGRUT loads it), OUT/render_<i>.png, OUT/side_by_side_<i>.jpg (real | render). Each pair is scored
by compare_eval.scores (sealed) with the metrics it builds: torchmetrics LPIPS AlexNet with normalize=True and SSIM
with data_range 1. OUT/views.json keeps each view's camera-to-world (OpenCV axes, dataset frame) and PINHOLE
intrinsics, so the Isaac Sim render (R2) can use the same six cameras. OUT/heldout.json has per-view scores and the
means; OUT_METRICS.json, if given, gets the flat means (lpips_alex, psnr, ssim).
After the model, each view goes through the same steps as threedgrut/render.py's render loop (feature decoder,
background, post-processing such as PPISP in novel-view mode), so a PPISP checkpoint is scored as 3DGRUT renders it.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_eval  # sealed scorer


def intrinsics(rays_dir):
    """PINHOLE fx, fy, cx, cy from camera-frame ray directions (as grut_depth.py), pixel centres at +0.5."""
    d = rays_dir
    h, w = d.shape[:2]
    fx = (w - 1) / (d[0, -1, 0] / d[0, -1, 2] - d[0, 0, 0] / d[0, 0, 2])
    fy = (h - 1) / (d[-1, 0, 1] / d[-1, 0, 2] - d[0, 0, 1] / d[0, 0, 2])
    cx, cy = 0.5 - fx * d[0, 0, 0] / d[0, 0, 2], 0.5 - fy * d[0, 0, 1] / d[0, 0, 2]
    return float(fx), float(fy), float(cx), float(cy), int(w), int(h)


class StaticPP:
    """PP_STATIC modes on a PPISP checkpoint (card 26). replica: the controller's exposure and colour with the learned
    vignetting and response curve, PPISP's own novel-view path (the gate); crf: exposure and colour neutral, vignetting
    off, the learned per-camera response curve; crf_vig: crf plus the learned vignetting; gg:GAIN,GAMMA: no PPISP, the
    Gaussians' render mapped by one global gain * x**gamma."""

    def __init__(self, pp, mode):
        self.pp, self.mode = pp, mode

    def __call__(self, rgb, pixel_coords, resolution, camera_idx, frame_idx, exposure_prior=None):
        import torch
        from ppisp import ppisp_apply
        if self.mode.startswith("gg:"):
            gain, gamma = (float(x) for x in self.mode[3:].split(","))
            return gain * rgb.clamp(min=0) ** gamma
        pp, (w, h), cam = self.pp, resolution, int(camera_idx)
        if self.mode == "replica":
            e, c = pp.controllers[cam](rgb.view(h, w, 3), exposure_prior)
            e, c = e.unsqueeze(0), c.unsqueeze(0)
        else:
            e, c = torch.zeros(1, device=rgb.device), torch.zeros(1, 8, device=rgb.device)
        vig = pp.vignetting_params if self.mode in ("replica", "crf_vig") else torch.zeros_like(pp.vignetting_params)
        return ppisp_apply(e, vig, c, pp.crf_params, rgb, pixel_coords, w, h, cam, 0)


def main():
    import torch
    from threedgrut.render import Renderer
    from threedgrut.utils.render import apply_background, apply_feature_decoder, apply_post_processing
    import threedgrut.datasets as datasets
    from torchmetrics.image import StructuralSimilarityIndexMeasure
    from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
    ckpt, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    metrics = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(),
               "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
    renderer = Renderer.from_checkpoint(ckpt, os.path.join(out, "render_tmp"), computes_extra_metrics=False)
    if os.environ.get("PP_STATIC"):  # card 26: a fixed post-process in place of PPISP's per-view controller
        renderer.post_processing = StaticPP(renderer.post_processing, os.environ["PP_STATIC"])
    ctrl = []  # card 35: LOG_CTRL=1 keeps each view's controller output (exposure in EV, the 8 colour parameters)
    if os.environ.get("LOG_CTRL") and hasattr(renderer.post_processing, "controllers"):
        for c in renderer.post_processing.controllers:
            c.register_forward_hook(lambda m, i, o: ctrl.append({"exposure": float(o[0].reshape(-1)[0]), "color": [round(float(x), 5) for x in o[1].reshape(-1)]}))
    train, val = datasets.make(name=renderer.conf.dataset.type, config=renderer.conf, ray_jitter=None)
    names = [os.path.basename(p) for p in getattr(val, "image_paths", [])] or [None] * len(val)
    items = val
    if os.environ.get("SPLIT") == "train":  # card 28: 6 training views, every len/6th, to choose settings without the held-out photos
        val, idx = train, [k * len(train) // 6 for k in range(6)]
        names = [os.path.basename(train.image_paths[j]) if hasattr(train, "image_paths") else None for j in idx]
        items = torch.utils.data.Subset(train, idx)
    rows, views = [], []
    hdr_from, png_from = os.environ.get("HDR_FROM"), os.environ.get("PNG_FROM")
    with torch.no_grad():
        for i, batch in enumerate(torch.utils.data.DataLoader(items, batch_size=1, shuffle=False, num_workers=0)):
            b = val.get_gpu_batch_with_intrinsics(batch)
            o = renderer.model(b)  # then the steps of render.py's loop, in its order
            if renderer.feature_decoder is not None:
                o = apply_feature_decoder(renderer.feature_decoder, o, b, training=False, center_ray_encoding=bool(
                    getattr(renderer.conf.model.nht_decoder, "center_ray_encoding", False)))
            o = apply_background(renderer.model.background, o, b, training=False)
            if hdr_from:  # card 27: Isaac's HdrColor in place of 3DGRUT's radiance; the alpha mask stays 3DGRUT's
                o["pred_features"] = torch.from_numpy(np.load(f"{hdr_from}/hdr_{i}.npy").astype(np.float32))[None].cuda()
                if os.environ.get("HDR_SCALE"):  # card 30: Isaac's HDR brought to 3DGRUT's radiance scale (fixed on training views)
                    o["pred_features"] = (float(os.environ["HDR_SCALE"]) * o["pred_features"].clamp(min=0) ** float(os.environ.get("HDR_GAMMA", "1"))).clamp(0, float(os.environ["HDR_CLIP"]))
            if os.environ.get("SAVE_RAD"):  # card 30: 3DGRUT's unclipped float radiance, the calibration target
                np.save(os.path.join(out, f"rad_{i}.npy"), o["pred_features"][0, ..., :3].float().cpu().numpy().astype(np.float16))
            rad = o["pred_features"][0, ..., :3].float().cpu().numpy()  # what post-processing sees (LOG_CTRL's background mean)
            if renderer.post_processing is not None and not os.environ.get("NO_POST") and not png_from:  # NO_POST=1: the Gaussians alone (card 25)
                o = apply_post_processing(renderer.post_processing, o, b, training=False)
            pred = (o["pred_rgb"] if "pred_rgb" in o else o["pred_features"])[0, ..., :3].clip(0, 1).cpu().numpy()  # bb203b1 names it pred_features
            if png_from:  # card 27: score an Isaac render DIR:PREFIX (PREFIX_<i>.png) against the same photo
                d, pre = png_from.rsplit(":", 1)
                pred = np.asarray(Image.open(f"{d}/{pre}_{i}.png"), np.float32)[..., :3] / 255
            gt = b.rgb_gt[0].clip(0, 1).cpu().numpy()
            alpha = o["pred_opacity"][0, ..., 0].cpu().numpy()
            s = compare_eval.scores(pred, gt, alpha > 0.5, metrics)
            s["view"] = names[i] or f"view_{i}"
            if os.environ.get("LOG_CTRL"):
                s["ctrl"] = ctrl[-1] if ctrl else None
                s["input_mean_alpha_le_0.5"] = float(rad[alpha <= 0.5].mean()) if (alpha <= 0.5).any() else None
            rows.append(s)
            real8, rend8 = ((x * 255).round().astype(np.uint8) for x in (gt, pred))
            Image.fromarray(real8).save(os.path.join(out, f"real_{i}.png"))
            Image.fromarray(rend8).save(os.path.join(out, f"render_{i}.png"))
            Image.fromarray(np.concatenate([real8, rend8], 1)).save(os.path.join(out, f"side_by_side_{i}.jpg"), quality=90)
            fx, fy, cx, cy, w, h = intrinsics(b.rays_dir[0].cpu().numpy())
            views.append({"index": i, "name": s["view"], "T_world_from_cam": b.T_to_world[0].cpu().numpy().tolist(),
                          "fx": fx, "fy": fy, "cx": cx, "cy": cy, "w": w, "h": h})
            print(json.dumps(s), flush=True)
    mean = {k: float(np.mean([r[k] for r in rows])) for k in ("psnr", "ssim", "lpips", "coverage")}
    json.dump({"views": rows, "mean": mean, "n_views": len(rows)}, open(os.path.join(out, "heldout.json"), "w"), indent=1)
    json.dump(views, open(os.path.join(out, "views.json"), "w"), indent=1)
    if len(sys.argv) > 3:
        json.dump({"lpips_alex": round(mean["lpips"], 4), "psnr": round(mean["psnr"], 3), "ssim": round(mean["ssim"], 4),
                   "n_views": len(rows)}, open(sys.argv[3], "w"), indent=1)
    print("mean", json.dumps(mean))


if __name__ == "__main__":
    if len(sys.argv) == 1:  # self-check: rays of a known pinhole give its intrinsics back
        fx, fy, cx, cy, w, h = 500.0, 480.0, 320.0, 240.0, 640, 480
        u, v = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
        d = np.stack([(u - cx) / fx, (v - cy) / fy, np.ones_like(u)], -1)
        assert np.allclose(intrinsics(d)[:4], (fx, fy, cx, cy), rtol=1e-6), intrinsics(d)
        print("ok")
    else:
        main()
