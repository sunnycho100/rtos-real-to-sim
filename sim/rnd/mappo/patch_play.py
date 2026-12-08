"""Write PLAY_LOG.py: Isaac Lab's skrl play.py plus a per-step log of the object-to-goal distance of env 0 (Shadow Hand
handover), so the contact sheet can be built by rule from the step the success predicate (distance < 0.1 m) first holds.

  python patch_play.py SRC_PLAY_PY OUT_PY OUT_JSON

Log index j is the distance after env step j + 1, which is video frame j + 1 (frame 0 is the reset frame).
"""
import sys

src, out, log = sys.argv[1:4]
s = open(src).read()
step = "                    obs, _, _, _, _ = env.step(actions)\n                    states = env.state()\n"
assert s.count(step) == 1, "play.py loop changed"
s = s.replace(step, step + """                    _u = env
                    for _ in range(12):
                        if hasattr(_u, "object_pos") and hasattr(_u, "goal_pos"):
                            break
                        _u = getattr(_u, "unwrapped", None) or getattr(_u, "_unwrapped", None) or getattr(_u, "env")
                    _DIST.append(float(torch.linalg.norm(_u.object_pos[0] - _u.goal_pos[0])))
""")
close = "            # close the simulator\n            env.close()\n"
assert s.count(close) == 1
s = s.replace(close, f"            import json as _json\n            _json.dump({{'dist_after_step': _DIST}}, open({log!r}, 'w'))\n" + close)
s = s.replace("def main():\n", "_DIST = []\n\n\ndef main():\n", 1)
open(out, "w").write(s)
print("WROTE", out)
