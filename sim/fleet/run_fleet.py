"""Seeded fleet trials of one scenario: robots, stations, tasks and an allocation rule, with a video, a 12-frame
contact sheet and a trajectory per trial. Score afterwards with the sealed score_fleet.py.

  python sim/fleet/run_fleet.py experiments/fleet/<id> --scenario sim/fleet/scenarios/<name>.json --seeds 0-19 \\
      [--backend kin|isaac] [--robots N] [--allocation fixed|nearest|auction]
  python sim/fleet/run_fleet.py                     self-check (kinematic backend, Mac)

Backends: `isaac` steps the stock RL walking policies in Isaac Sim (inside the CHTC container, sim/fleet/chtc/);
`kin` integrates the same velocity commands as points (Mac, for tests and for checking a scenario before GPU time;
never reported as a robot result). Writes <dir>/raw/seed_NN.json, <dir>/evidence/seed_NN_sheet.jpg and, under
$RTOS_ARTIFACTS/evidence/<id>/, seed_NN.mp4 and seed_NN_traj.csv.

Controller (same for both backends, 50 Hz): each robot works through its tasks; a task is a list of station stops,
each held for its dwell. A station holds one robot at a time: a robot leaves for its next stop only once it owns it,
and lets go when it leaves (or when the task ends). Steering and giving way are demos/fleet.py `command` (right of
way: moving robots, then waiting ones, then idle ones; by index within each). A robot that waits (for a station, or with no work left) where another robot's station is
within 1.5 m walks back toward its start, so it cannot block the robot it waits for. Allocation: fixed (the scenario's robot per task), nearest (a free robot takes the open task
whose first stop is nearest it), auction (sequential single-item auction at t=0: each round the task and robot with the
earliest finish time, from straight-line distance over the robot's top speed plus dwells, is assigned).
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "sim", "sunny-isaac-sim", "demos"))
sys.path.insert(0, HERE)  # the CHTC job ships fleet.py next to this file
from fleet import command, smooth  # noqa: E402

ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))
VMAX = {"h1": 0.6, "spot": 1.0, "go2": 0.8, "anymal": 0.8}  # as multi_robot_scene.py
CTRL_DT = 0.02
VTURN = {k: float(os.environ.get("FLEET_VTURN", 0.0)) for k in VMAX}  # dev knob until a value is chosen
WMAX = float(os.environ.get("FLEET_WMAX", 0.8))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def seeds_arg(s):
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def sample_robots(scen, seed, n=None):
    """Robots with jittered starts: list of {body, kind, x, y, yaw} (yaw in radians)."""
    r, j = np.random.default_rng(seed), scen["jitter"]
    out = []
    for i, rb in enumerate(scen["robots"][:n]):
        x, y, yaw = rb["start"]
        dx, dy = r.uniform(-j["start_xy_m"], j["start_xy_m"], 2)
        dyaw = r.uniform(-j["start_yaw_deg"], j["start_yaw_deg"])
        out.append({"body": f"{rb['kind']}_{i}", "kind": rb["kind"], "x": x + dx, "y": y + dy,
                    "yaw": math.radians(yaw + dyaw)})
    return out


def auction(robots, tasks, stations):
    """Sequential single-item auction: per-robot task queues minimising each round's earliest finish time."""
    free_t = [0.0] * len(robots)
    pos = [(r["x"], r["y"]) for r in robots]
    queues, open_ = [[] for _ in robots], list(range(len(tasks)))
    while open_:
        best = None
        for k in open_:
            stops = [stations[s] for s in tasks[k]["stops"]]
            for i, r in enumerate(robots):
                v, p, cost = VMAX[r["kind"]], pos[i], free_t[i]
                for sx, sy, dwell in stops:
                    cost += math.dist(p, (sx, sy)) / v + dwell
                    p = (sx, sy)
                if best is None or cost < best[0]:
                    best = (cost, k, i, p)
        cost, k, i, p = best
        queues[i].append(k)
        free_t[i], pos[i] = cost, p
        open_.remove(k)
    return queues


class Fleet:
    """Task allocation, station ownership and velocity commands for all robots."""

    def __init__(self, scen, robots, allocation):
        self.st, self.tasks, self.robots, self.alloc = scen["stations"], scen["tasks"], robots, allocation
        self.reach = scen.get("controller_reach_m", 0.35)
        n = len(robots)
        if allocation == "fixed":
            self.queue = [[k for k, t in enumerate(self.tasks) if t["robot"] == i] for i in range(n)]
        elif allocation == "auction":
            self.queue = auction(robots, self.tasks, self.st)
        elif allocation == "nearest":
            self.queue = [[] for _ in range(n)]
        else:
            raise ValueError(allocation)
        self.open = set(range(len(self.tasks))) - {k for q in self.queue for k in q}
        self.cur = [None] * n      # task index in progress
        self.stop = [0] * n        # stop index within it
        self.since = [None] * n    # arrival time at the current stop
        self.owner = {}            # station -> robot
        self.events, self.cmd = [], [np.zeros(3, np.float32) for _ in range(n)]
        self.home = [(r["x"], r["y"]) for r in robots]
        self.stalls, self._moving_since = [], [None] * n  # (t, pose) when robot i was first commanded to move

    STALL_S, STALL_M, STALL_RAD = 3.0, 0.05, 0.05

    def _watch(self, i, p, cmd, t):
        """Flag a robot commanded to move for STALL_S whose pose barely changed: a frozen articulation (card 08's
        sleeping Go2) or a robot pinned against something. Logged once per stretch in self.stalls and printed."""
        if abs(cmd[0]) + abs(cmd[1]) < 0.1 and abs(cmd[2]) < 0.3:
            self._moving_since[i] = None
            return
        if self._moving_since[i] is None:
            self._moving_since[i] = (t, p)
            return
        t0, p0 = self._moving_since[i]
        if t - t0 >= self.STALL_S:
            dyaw = abs(math.atan2(math.sin(p[2] - p0[2]), math.cos(p[2] - p0[2])))
            if math.dist(p[:2], p0[:2]) < self.STALL_M and dyaw < self.STALL_RAD:
                ev = {"t": round(t0, 2), "robot": i, "body": self.robots[i]["body"], "x": round(p[0], 2), "y": round(p[1], 2)}
                self.stalls.append(ev)
                print(f"[fleet] STALL: {ev['body']} commanded to move since {t0:.1f} s but its pose has not changed", flush=True)
                self._moving_since[i] = (float("inf"), p)  # once per stretch, until the command drops
            else:
                self._moving_since[i] = (t, p)

    def _next_task(self, i, pos, t):
        if self.queue[i]:
            k = self.queue[i].pop(0)
        elif self.alloc == "nearest" and self.open:
            k = min(sorted(self.open), key=lambda k: math.dist(pos[:2], self.st[self.tasks[k]["stops"][0]][:2]))
            self.open.discard(k)
        else:
            return
        self.cur[i], self.stop[i], self.since[i] = k, 0, None
        self.events.append({"t": round(t, 3), "robot": i, "task": k})

    def _claim(self, i, name):
        if self.owner.get(name, i) == i:
            self.owner[name] = i
            return True
        return False

    def goal(self, i, pos, t):
        if self.cur[i] is None:
            self._next_task(i, pos, t)
            if self.cur[i] is None:
                return None
        stops = self.tasks[self.cur[i]]["stops"]
        name = stops[self.stop[i]]
        if self.owner.get(name) != i and not self._claim(i, name):
            return None  # wait where it stands
        sx, sy, dwell = self.st[name]
        if self.since[i] is None and math.dist(pos[:2], (sx, sy)) < self.reach:
            self.since[i] = t
        if self.since[i] is not None and t - self.since[i] >= dwell:
            if self.stop[i] + 1 < len(stops):
                nxt = stops[self.stop[i] + 1]
                if self._claim(i, nxt):
                    del self.owner[name]
                    self.stop[i], self.since[i] = self.stop[i] + 1, None
                    return tuple(self.st[nxt][:2])
            else:
                del self.owner[name]
                self.cur[i] = None
                return self.goal(i, pos, t)
        return (sx, sy)

    def update(self, poses, t):
        """poses: list of (x, y, yaw). Updates and returns self.cmd (body-frame vx, vy, wz per robot)."""
        goals = [self.goal(i, p, t) for i, p in enumerate(poses)]
        # right of way: moving robots, then robots waiting for a station, then idle ones; by index within each
        rank = sorted(range(len(poses)), key=lambda j: (self.cur[j] is None, goals[j] is None, j))
        for i, (r, p) in enumerate(zip(self.robots, poses)):
            g = goals[i]
            higher = [poses[j][:2] for j in rank[:rank.index(i)]]
            lower = [poses[j][:2] for j in rank[rank.index(i) + 1:]]
            if g is None and any(o != i and math.dist(p[:2], self.st[s][:2]) < 1.5 for s, o in self.owner.items()):
                g = self.home[i]  # waiting on a station someone else is heading for: clear it (else both wait forever)
            new = command(p, p[:2] if g is None else g, higher, VMAX[r["kind"]], () if g is None else lower,
                          holonomic=r["kind"] != "h1", wmax=WMAX,
                          vturn=0.0 if g is None or r["kind"] == "h1" else VTURN[r["kind"]])  # waiting robots still give way
            self.cmd[i][:] = smooth(self.cmd[i], new)
            self._watch(i, p, self.cmd[i], t)
        return self.cmd

    def finished(self):
        return not self.open and all(c is None for c in self.cur) and not any(self.queue)


SPAWN_Z = {"h1": 1.05, "go2": 0.4, "anymal": 0.6, "spot": 0.6}


def run_kin(scen, robots, fleet, frame_cb):
    """Points following the commands exactly. Returns traj rows."""
    pose = np.array([[r["x"], r["y"], r["yaw"]] for r in robots], float)
    rows, t = [], 0.0
    while t <= scen["time_limit_s"]:
        cmd = fleet.update([tuple(p) for p in pose], t)
        for i, (r, p) in enumerate(zip(robots, pose)):
            rows.append((t, r["body"], p[0], p[1], SPAWN_Z[r["kind"]], math.cos(p[2] / 2), 0, 0, math.sin(p[2] / 2)))
        frame_cb(t, pose)
        if fleet.finished() and t > 2.5:
            break
        for p, (vx, vy, wz) in zip(pose, cmd):
            c, s = math.cos(p[2]), math.sin(p[2])
            p += CTRL_DT * np.array([c * vx - s * vy, s * vx + c * vy, wz])
        t += CTRL_DT
    return rows


class TopDown:
    """Top-down frames of stations and robots (kin backend video). ponytail: PIL circles, no scene geometry."""

    def __init__(self, scen, robots, size=480):
        from PIL import Image, ImageDraw
        self.Image, self.Draw, self.scen, self.robots, self.size = Image, ImageDraw, scen, robots, size
        pts = [s[:2] for s in scen["stations"].values()] + [(r["x"], r["y"]) for r in robots]
        lo, hi = np.min(pts, 0) - 1.5, np.max(pts, 0) + 1.5
        self.lo, self.scale = lo, size / max(hi - lo)
        self.frames, self.every = [], int(round(1 / 25 / CTRL_DT)) or 1
        self.n = 0

    def px(self, x, y):
        return ((x - self.lo[0]) * self.scale, self.size - (y - self.lo[1]) * self.scale)

    def __call__(self, t, pose):
        self.n += 1
        if (self.n - 1) % 2:  # 25 fps
            return
        im = self.Image.new("RGB", (self.size, self.size), (235, 235, 230))
        d = self.Draw.Draw(im)
        for name, (x, y, _) in self.scen["stations"].items():
            cx, cy = self.px(x, y)
            d.rectangle([cx - 6, cy - 6, cx + 6, cy + 6], outline=(40, 40, 40))
            d.text((cx + 8, cy - 6), name, fill=(40, 40, 40))
        cols = [(200, 60, 50), (50, 90, 200), (40, 150, 70), (160, 90, 180), (220, 150, 30)]
        for i, (p, r) in enumerate(zip(pose, self.robots)):
            cx, cy = self.px(p[0], p[1])
            rr = self.scen["body_radius_m"][r["kind"]] * self.scale
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=cols[i % len(cols)])
            d.line([cx, cy, cx + rr * math.cos(p[2]), cy - rr * math.sin(p[2])], fill=(0, 0, 0), width=2)
        d.text((6, 6), f"t {t:5.1f} s", fill=(0, 0, 0))
        self.frames.append(im)


def write_video(frames, path, fps=25):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    w, h = frames[0].size
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                          "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.convert("RGB").tobytes())
    p.stdin.close()
    assert p.wait() == 0, f"ffmpeg failed on {path}"


def sheet_index(n_frames, event=None, gap=12):
    """Frame indices for a contact sheet, by rule (division README): 8 evenly spaced, then 4 ending at the event frame,
    `gap` frames apart (about 0.5 s at 25 fps). event: the first frame where the success predicate holds; None means the
    last frame, which is right for both outcomes here because the runner stops a trial the step its tasks are done and a
    failed trial's sheet ends on its last frames. ponytail: no recomputation from the scorer's predicate."""
    last = n_frames - 1
    e = last if event is None else min(max(int(event), 0), last)
    even = np.linspace(0, last, 8).round().astype(int).tolist()
    return even + [max(0, e - k * gap) for k in (3, 2, 1, 0)]


def write_sheet(frames, path, cols=4, width=320, event=None):
    """Contact sheet of sheet_index(len(frames), event) tiled 4 by 3, each tile labelled; the last row is the event."""
    from PIL import Image, ImageDraw
    idx = sheet_index(len(frames), event)
    tiles = [frames[i].convert("RGB").resize((width, int(width * frames[i].size[1] / frames[i].size[0]))) for i in idx]
    w, h = tiles[0].size
    sheet = Image.new("RGB", (cols * w, -(-len(idx) // cols) * h), (255, 255, 255))
    for k, tile in enumerate(tiles):
        label = f"{k + 1}/8" if k < 8 else f"end {k - 7}/4"
        ImageDraw.Draw(tile).text((4, h - 14), label, fill=(255, 255, 0))
        sheet.paste(tile, ((k % cols) * w, (k // cols) * h))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sheet.save(path, quality=85)


def write_traj(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("t,body,x,y,z,qw,qx,qy,qz\n")
        f.writelines(f"{t:.2f},{b},{x:.3f},{y:.3f},{z:.3f},{qw:.4f},{qx:.4f},{qy:.4f},{qz:.4f}\n"
                     for t, b, x, y, z, qw, qx, qy, qz in rows)


def run_seed(out, scen, seed, backend, n_robots, allocation, frames_dir=None):
    """One trial. frames_dir: the isaac backend's captured PNGs (it runs the sim itself and passes rows in)."""
    rid = os.path.basename(os.path.abspath(out))
    robots = sample_robots(scen, seed, n_robots)
    fleet = Fleet(scen, robots, allocation)
    tag = f"seed_{seed:02d}"
    if backend == "kin":
        cam = TopDown(scen, robots)
        rows = run_kin(scen, robots, fleet, cam)
        frames, frames_top = cam.frames, None  # the kin video is already top-down
    else:
        from isaac_backend import run_isaac  # imports Isaac Sim; only inside the container
        rows, frames, frames_top = run_isaac(scen, robots, fleet, seed)
    vid_rel = f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}.mp4"
    traj_rel = f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}_traj.csv"
    sheet_rel = os.path.relpath(os.path.join(out, "evidence", f"{tag}_sheet.jpg"), ROOT)
    art = os.environ.get("FLEET_ARTIFACTS_OUT")  # CHTC: write artifacts into the job dir, copied over afterwards
    base = os.path.join(art, rid) if art else os.path.join(ARTIFACTS, "evidence", rid)
    write_video(frames, os.path.join(base, f"{tag}.mp4"))
    write_traj(rows, os.path.join(base, f"{tag}_traj.csv"))
    write_sheet(frames, os.path.join(out, "evidence", f"{tag}_sheet.jpg"))
    top = {}
    if frames_top:  # second view for the video judge: straight overhead, so no robot hides behind another
        write_video(frames_top, os.path.join(base, f"{tag}_top.mp4"))
        write_sheet(frames_top, os.path.join(out, "evidence", f"{tag}_top_sheet.jpg"), width=480)
        top = {"video_top": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}_top.mp4",
               "sheet_top": os.path.relpath(os.path.join(out, "evidence", f"{tag}_top_sheet.jpg"), ROOT)}
    commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    raw = {"seed": seed, "backend": backend, "allocation": allocation, "commit": commit or os.environ.get("FLEET_COMMIT"),
           "env_sha256": os.environ.get("FLEET_ENV_SHA"), "robots": robots, "assign": fleet.events, "stalls": fleet.stalls, "steps": len(rows) // len(robots),
           "sim_seconds": round(rows[-1][0], 2), "video": vid_rel, "sheet": sheet_rel, "traj": traj_rel, **top}
    os.makedirs(os.path.join(out, "raw"), exist_ok=True)
    with open(os.path.join(out, "raw", f"{tag}.json"), "w") as f:
        json.dump(raw, f, indent=1)
    return raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--seeds", default=None, help="e.g. 0-19; default the scenario's seeds")
    ap.add_argument("--backend", default="kin", choices=["kin", "isaac"])
    ap.add_argument("--robots", type=int, default=None, help="use the first N robots of the scenario")
    ap.add_argument("--allocation", default=None, choices=["fixed", "nearest", "auction"])
    a = ap.parse_args()
    scen = json.load(open(a.scenario))
    seeds = seeds_arg(a.seeds) if a.seeds else scen["seeds"]
    assert a.backend == "kin" or len(seeds) == 1, "isaac: one seed per process (sim/fleet/chtc/fleet_job.sh loops)"
    for s in seeds:
        raw = run_seed(a.out, scen, s, a.backend, a.robots, a.allocation or scen["allocation"])
        print(f"seed {s} done, {raw['sim_seconds']} s, tasks given {len(raw['assign'])}", flush=True)
    if a.backend == "isaac":
        import isaac_backend
        isaac_backend.close()


def _selfcheck():
    import tempfile
    scen = {"name": "t", "stations": {"pick": [0.0, 0.0, 1.0], "d1": [4.0, 2.0, 0.0], "d2": [4.0, -2.0, 0.0]},
            "robots": [{"kind": "go2", "start": [-3.0, 1.5, 0]}, {"kind": "h1", "start": [-3.0, -1.5, 0]}],
            "tasks": [{"stops": ["pick", "d1"], "robot": 0}, {"stops": ["pick", "d2"], "robot": 1}],
            "allocation": "fixed", "seeds": [0, 1], "jitter": {"start_xy_m": 0.1, "start_yaw_deg": 5},
            "time_limit_s": 60, "reach_m": 0.5, "body_radius_m": {"go2": 0.35, "h1": 0.3},
            "thresholds": {"fall_frac": 0.5, "near_miss_margin_m": 0.3, "idle_speed_mps": 0.1, "idle_window_s": 0.5}}
    assert sheet_index(100) == [0, 14, 28, 42, 57, 71, 85, 99, 63, 75, 87, 99] and sheet_index(20, event=5)[8:] == [0, 0, 0, 5]
    # auction: the faster Go2 near the pick gets the first task; ties broken by order
    q = auction(sample_robots(scen, 0), scen["tasks"], scen["stations"])
    assert sorted(k for qq in q for k in qq) == [0, 1], q
    d = tempfile.mkdtemp()
    os.environ["FLEET_ARTIFACTS_OUT"] = d
    sp = os.path.join(d, "s.json")
    json.dump(scen, open(sp, "w"))
    import score_fleet
    out = os.path.join(d, "run")
    for alloc in ("fixed", "nearest", "auction"):
        for s in scen["seeds"]:
            raw = run_seed(out, scen, s, "kin", None, alloc)
            assert not raw["stalls"], raw["stalls"]  # points always follow their commands
            raw["traj"] = os.path.join(d, "run", f"seed_{s:02d}_traj.csv")
            raw["video"] = os.path.join(d, "run", f"seed_{s:02d}.mp4")
            json.dump(raw, open(os.path.join(out, "raw", f"seed_{s:02d}.json"), "w"))
        m = score_fleet.score(out, sp)
        assert m["n_success"] == 2 and m["tasks_done_share"] == 1.0, (alloc, m)
        assert m["min_separation_m"] > 0.65, (alloc, m)  # the station queue keeps them apart
    f = Fleet(scen, sample_robots(scen, 0), "fixed")  # a robot whose pose never changes while told to walk
    frozen = [(-3.0, 1.5, 0.0), (-3.0, -1.5, 0.0)]
    for k in range(250):
        f.update(frozen, k * CTRL_DT)
    assert [e["robot"] for e in f.stalls] == [0], f.stalls  # robot 1 waits for the station (not told to move)
    print("ok")


if __name__ == "__main__":
    _selfcheck() if len(sys.argv) == 1 else main()
