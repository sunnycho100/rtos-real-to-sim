"""Isaac Lab's stock play (unified play.py CLI) with one addition: every env step appends the robots' base heights
(scene["robot"].data.root_pos_w z) to LOG, written at exit. Task, env, published checkpoint and policy are stock.

  python.sh isaaclab_height.py LOG.json --rl_library rsl_rl --task Isaac-Velocity-Flat-UnitreeGo2 --num_envs 16 \
      --headless --video --video_length 500
"""
import atexit
import json
import sys

log = sys.argv.pop(1)
Z = []
atexit.register(lambda: json.dump({"base_z_per_step": Z}, open(log, "w")))

import warp as wp  # noqa: E402  (as scripts/reinforcement_learning/play.py)

wp.config.enable_backward = False
from isaaclab_rl.rsl_rl import vecenv_wrapper  # noqa: E402

_step = vecenv_wrapper.RslRlVecEnvWrapper.step


def step(self, actions):
    out = _step(self, actions)
    Z.append([float(z) for z in self.unwrapped.scene["robot"].data.root_pos_w[:, 2].tolist()])
    return out


vecenv_wrapper.RslRlVecEnvWrapper.step = step
from isaaclab_rl.entrypoints import run_play_cli  # noqa: E402

raise SystemExit(run_play_cli(sys.argv[1:]))
