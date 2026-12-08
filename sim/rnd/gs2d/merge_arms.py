"""Combine the two arms of rnd card 20261208-10 (2DGS with and without the MoGe-2 prior, full length) into one metrics.json.

  python merge_arms.py PRIOR_METRICS NOPRIOR_METRICS OUT_METRICS

Each input is the metrics.json that score.py wrote inside its CHTC job. The output keeps every field of each arm under
prior_* and noprior_* and adds the differences the card names.
"""
import json
import sys

p, n = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
keys = ("f1_2cm", "f1_5cm", "accuracy_5cm", "completeness_5cm", "psnr", "ssim", "lpips_alex", "train_seconds")
out = {"run_id": "20261208-10-gs2d-prior-full", "script": "sim/rnd/gs2d/merge_arms.py", "scene": p["scene"], "split": p["split"],
       "n_trials": 2, "seeds": [0], "commit": p.get("commit"), "gpu_prior": p.get("gpu"), "gpu_noprior": n.get("gpu")}
for k in keys:
    out[f"prior_{k}"], out[f"noprior_{k}"] = p.get(k), n.get(k)
out["f1_5cm"] = p["f1_5cm"]  # the card's headline metric is the prior arm
out["delta_f1_5cm_prior_minus_noprior"] = p["f1_5cm"] - n["f1_5cm"]
out["delta_psnr_prior_minus_noprior"] = p["psnr"] - n["psnr"]
out["depth_selfcheck_prior"], out["depth_selfcheck_noprior"] = p.get("depth_selfcheck"), n.get("depth_selfcheck")
json.dump(out, open(sys.argv[3], "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}, indent=1))
