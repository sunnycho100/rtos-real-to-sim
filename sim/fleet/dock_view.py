"""Close view of the dock for a scored point-mass delivery card, rebuilt from the card's saved trajectories.

  python sim/fleet/dock_view.py CARD_DIR [--half 2.5] [--follow]   --follow centres the window on the pair at the closest approach

Per seed: renders seed_NN_top.mp4 (a top-down window centred on the dock, half width --half metres) from the executed
trajectory CSV, and records in raw/seed_NN.json video_top, sheet_top and k_top, the frame at the closest approach of the
two robots (from the logged positions, a rule fixed before any sheet is looked at). make_sheets.py then builds
seed_NN_top_sheet.jpg: 8 evenly spaced frames plus 4 around k_top. Needs PIL and ffmpeg (Mac mini).
"""
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_fleet  # noqa: E402

DOCK = (-6.65, 1.01)


def main(card, half=2.5, follow=False):
    scen = json.load(open(os.path.join(HERE, "scenarios", "grid_deliveries.json")))
    rid = os.path.basename(os.path.abspath(card))
    base = os.path.join(run_fleet.ARTIFACTS, "evidence", rid)
    for f in sorted(os.listdir(os.path.join(card, "raw"))):
        raw = json.load(open(os.path.join(card, "raw", f)))
        seed, tag = raw["seed"], f"seed_{raw['seed']:02d}"
        rows = list(csv.DictReader(open(os.path.join(base, f"{tag}_traj.csv"))))
        by_t = {}
        for r in rows:
            by_t.setdefault(float(r["t"]), {})[r["body"]] = r
        names = [r["body"] for r in raw["robots"]]
        centre = DOCK
        pos = {t: [(float(by_t[t][n]["x"]), float(by_t[t][n]["y"])) for n in names] for t in by_t}
        pairs = [(i, j) for i in range(len(names)) for j in range(i + 1, len(names))]
        best = (math.inf, 0.0, (0, 1))  # closest approach of any two robots (logged positions)
        for t in sorted(pos):
            for i, j in pairs:
                d = math.dist(pos[t][i], pos[t][j])
                if d < best[0]:
                    best = (d, t, (i, j))
        if follow:  # close-up: the window is centred on the closest pair's midpoint at the closest approach
            i, j = best[2]
            centre = tuple((pos[best[1]][i][a] + pos[best[1]][j][a]) / 2 for a in (0, 1))
        cam = run_fleet.TopDown(scen, raw["robots"], window=(centre[0], centre[1], half))
        for t in sorted(by_t):
            pose = []
            for n in names:
                r = by_t[t][n]
                pose.append((float(r["x"]), float(r["y"]), 2 * math.atan2(float(r["qz"]), float(r["qw"]))))
            cam(t, pose)
        k_top = min(range(len(cam.frame_t)), key=lambda i: abs(cam.frame_t[i] - best[1]))
        run_fleet.write_video(cam.frames, os.path.join(base, f"{tag}_top.mp4"))
        raw.update({"video_top": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}_top.mp4",
                    "sheet_top": os.path.join(os.path.dirname(raw["sheet"]), f"{tag}_top_sheet.jpg"),
                    "k_top": k_top, "closest_approach_m_logged": round(best[0], 4), "closest_approach_t": best[1]})
        json.dump(raw, open(os.path.join(card, "raw", f), "w"), indent=1)
        print(tag, "closest", round(best[0], 3), "at", best[1], "frame", k_top, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[sys.argv.index("--half") + 1]) if "--half" in sys.argv else 2.5, "--follow" in sys.argv)
