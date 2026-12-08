"""Learning-curve sheet for an rnd MAPPO vs IPPO run (evidence only; numbers come from metrics.json).

  python plot_curves.py RUN_DIR OUT_PNG       RUN_DIR holds <ARM>_<SEED>/logs/skrl/shadow_hand_over/*/events*
"""
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

run, out = sys.argv[1], sys.argv[2]
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for d in sorted(glob.glob(os.path.join(run, "*_*", "logs", "skrl", "shadow_hand_over", "*", ""))):
    name = d.split(os.sep)[len(run.rstrip(os.sep).split(os.sep))]
    ea = EventAccumulator(d, size_guidance={"scalars": 0})
    ea.Reload()
    style = "-" if name.startswith("MAPPO") else "--"
    for a, tag in zip(ax, ("Info / dist_goal", "Reward / Total reward (mean)")):
        s = ea.Scalars(tag)
        a.plot([e.step for e in s], [e.value for e in s], style, label=name)
ax[0].axhline(0.1, color="grey", lw=0.8)
ax[0].set_title("mean object-to-goal distance (m); grey = 0.1 m success")
ax[1].set_title("mean total reward per episode")
for a in ax:
    a.set_xlabel("timestep (x 2048 envs)")
    a.legend()
fig.tight_layout()
fig.savefig(out, dpi=110)
print("wrote", out)
