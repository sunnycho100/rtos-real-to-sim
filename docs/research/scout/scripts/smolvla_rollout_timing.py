"""Time SmolVLA select_action on random 256x256 inputs, no rendering, in the LIBERO eval pattern
(n_action_steps=10: one forward pass per 10 env steps). Usage: smolvla_rollout_timing.py DEVICE CALLS"""
import sys, time, json, statistics, torch
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
from lerobot.policies.factory import make_pre_post_processors
dev, n = sys.argv[1], int(sys.argv[2])
t0 = time.time()
p = SmolVLAPolicy.from_pretrained("lerobot/smolvla_libero").to(dev).eval()
pre, post = make_pre_post_processors(p.config, "lerobot/smolvla_libero", preprocessor_overrides={"device_processor": {"device": dev}})
load = time.time() - t0
torch.manual_seed(0)
def obs():
    return {"observation.images.camera1": torch.rand(1, 3, 256, 256, device=dev),
            "observation.images.camera2": torch.rand(1, 3, 256, 256, device=dev),
            "observation.state": torch.randn(1, 8, device=dev),
            "task": ["put the black bowl on the plate"]}
lat = []
with torch.no_grad():
    for i in range(n):
        t = time.time(); a = post(p.select_action(pre(obs())))
        if dev == "mps": torch.mps.synchronize()
        lat.append(time.time() - t)
infer = [x for i, x in enumerate(lat) if i % 10 == 0]   # the calls that ran a forward pass
out = {"device": dev, "calls": n, "load_s": round(load, 2), "chunk_calls": len(infer),
       "chunk_median_s": round(statistics.median(infer[1:] or infer), 3),
       "first_call_s": round(lat[0], 3), "mean_s_per_env_step": round(sum(lat[1:]) / (n - 1), 4)}
print(json.dumps(out))
