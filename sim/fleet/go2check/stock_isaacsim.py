"""Write a copy of Isaac Sim's stock go2_standalone.py that runs headless for one scripted circuit (--test) and logs the
Go2 base height every app frame; nothing else changes (stock grid scene, stock RobotPolicyRunner Go2 spec).

  python stock_isaacsim.py SRC_go2_standalone.py OUT.py LOG.json      then:  python.sh OUT.py --test
"""
import sys

src, out, log = sys.argv[1:4]
s = open(src).read()
for a, b in [('SimulationApp({"headless": False,', 'SimulationApp({"headless": True,'),
             ("        traveled.record(go2.articulation, mark=(loop_index == 0 and i in phase_boundaries))\n",
              "        traveled.record(go2.articulation, mark=(loop_index == 0 and i in phase_boundaries))\n"
              "        _Z.append(float(go2.articulation.get_world_poses()[0].numpy().reshape(-1)[2]))\n"),
             ("timeline.stop()\n", f"import json as _json\n_json.dump({{'base_z_per_frame': _Z}}, open({log!r}, 'w'))\ntimeline.stop()\n")]:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(out, "w").write("_Z = []\n" + s)
print("WROTE", out)
