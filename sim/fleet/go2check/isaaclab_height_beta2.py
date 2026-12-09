"""Run an Isaac Lab (v3.0.0-beta2) play script unchanged except that every env step appends the robots' base heights
(scene["robot"].data.root_pos_w z) to LOG, written at exit.

  python isaaclab_height_beta2.py LOG.json /opt/IsaacLab/scripts/reinforcement_learning/rsl_rl/play.py [play args]
"""
import atexit
import json
import runpy
import sys

log, script = sys.argv[1], sys.argv[2]
sys.argv = [script, *sys.argv[3:]]
Z = []
atexit.register(lambda: json.dump({"base_z_per_step": Z}, open(log, "w")))
sys.path.insert(0, script.rsplit("/", 1)[0])


def _patch():
    from isaaclab_rl.rsl_rl import RslRlVecEnvWrapper
    step = RslRlVecEnvWrapper.step

    def logged(self, actions):
        out = step(self, actions)
        Z.append([float(z) for z in self.unwrapped.scene["robot"].data.root_pos_w[:, 2].tolist()])
        return out
    RslRlVecEnvWrapper.step = logged


import builtins  # noqa: E402  patch once isaaclab_rl is importable (after play.py launches the app)

_imp = builtins.__import__


def _hook(name, *a, **k):
    mod = _imp(name, *a, **k)
    if name.startswith("isaaclab_rl.rsl_rl") and not getattr(_hook, "done", False):
        _hook.done = True
        _patch()
    return mod


builtins.__import__ = _hook
runpy.run_path(script, run_name="__main__")
