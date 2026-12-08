"""Write a scene USDA for a recon twin (through twin.json only, sim/manip/load_twin.py): the appearance referenced and
its collider made collidable, in the twin frame, so CooHOI's play.py --scene can load it.

  python.sh sim/fleet/twin_scene.py twins/delivery_area/v0.3 OUT.usda      (RTOS_ARTIFACTS holds the binaries)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "manip"))
import load_twin  # noqa: E402


def main(twin_dir, out):
    try:
        from pxr import Usd, UsdGeom
    except ImportError:  # Isaac Sim 6.1's python.sh has pxr only once Kit runs
        from isaacsim import SimulationApp
        app = SimulationApp({"headless": True})  # noqa: F841  (kept alive until exit)
        from pxr import Usd, UsdGeom
    twin = load_twin.load(twin_dir)  # checks every binary's sha256 against twin.json
    stage = Usd.Stage.CreateInMemory()  # built in memory, then exported
    mesh = load_twin.add_to_stage(stage, twin, "/World/twin")
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.SetDefaultPrim(stage.GetPrimAtPath("/World"))
    stage.GetRootLayer().Export(out)
    print(f"wrote {out}: {twin['scene']} {twin['version']}, collider {mesh}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
