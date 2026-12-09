"""Contact sheets for a scored fleet or CooHOI card, by the division rule, through harness/contact_sheet.py only.

  python sim/fleet/make_sheets.py CARD_DIR VIDEO_DIR      after score_fleet.py or score_coohoi.py wrote trials.jsonl
  python sim/fleet/make_sheets.py                         self-check

The success step K is the first video frame at which the trial's success predicate holds, from the scorer's output:
a delivery trial (score_fleet) succeeds when its last task is done (trials.jsonl end_s), so K is the first frame whose
sim time (raw frame_t) is at or past end_s; a CooHOI trial (score_coohoi) is judged when its episode ends, so K is the
last frame. A failed trial gets no K (contact_sheet ends on its last frames). Overhead videos (seed_NN_top.mp4) get
the same K. Records from the runner before 3dcf53cb have no frame_t: one frame was captured per render tick from
the start to the stop (sim_seconds), so K is end_s's share of the video's frame count. Needs OpenCV, so it runs on the Mac mini (sheets_on_mini.sh); writes the paths named in the raw records.
"""
import bisect
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "harness"))
sys.path.insert(0, os.environ.get("FLEET_HARNESS", ""))


def video_frames(path):
    import cv2
    return int(cv2.VideoCapture(path).get(cv2.CAP_PROP_FRAME_COUNT))


def success_frame(trial, raw, n_video=None):
    if not trial["success"]:
        return None
    if n_video:  # older runner: frames evenly spaced in sim time from 0 to sim_seconds
        return min(round(trial["end_s"] / raw["sim_seconds"] * (n_video - 1)), n_video - 1)
    if "frame_t" in raw:  # delivery trial: the frame the last task completes
        return min(bisect.bisect_left(raw["frame_t"], trial["end_s"]), len(raw["frame_t"]) - 1)
    return raw["n_frames"] - 1  # CooHOI: success is judged at the episode's end


def plan(card_dir, count=video_frames, video_dir=""):
    """(video basename, sheet path relative to the card's experiments root, K) for every sheet to build."""
    raws = {}
    for f in os.listdir(os.path.join(card_dir, "raw")):
        r = json.load(open(os.path.join(card_dir, "raw", f)))
        raws[r["seed"]] = r
    jobs = []
    for line in open(os.path.join(card_dir, "trials.jsonl")):
        t = json.loads(line)
        r = raws[t["seed"]]
        old = "frame_t" not in r and "n_frames" not in r  # runner before 3dcf53cb
        k = success_frame(t, r, count(os.path.join(video_dir, os.path.basename(r["video"]))) if old else None)
        jobs.append((os.path.basename(r["video"]), os.path.basename(r["sheet"]), k))
        if r.get("video_top"):
            jobs.append((os.path.basename(r["video_top"]), os.path.basename(r["sheet_top"]), r["k_top"] if "k_top" in r else k))
    return jobs


def main(card_dir, video_dir):
    from contact_sheet import build
    os.makedirs(os.path.join(card_dir, "evidence"), exist_ok=True)
    for video, sheet, k in plan(card_dir, video_dir=video_dir):
        picked = build(os.path.join(video_dir, video), os.path.join(card_dir, "evidence", sheet), k)
        print(sheet, "success step", k, "frames", picked)


def _selfcheck():
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "raw"))
    raws = [{"seed": 0, "video": "$X/seed_00.mp4", "sheet": "e/seed_00_sheet.jpg", "video_top": "$X/seed_00_top.mp4",
             "sheet_top": "e/seed_00_top_sheet.jpg", "frame_t": [i * 0.04 for i in range(500)]},
            {"seed": 1, "video": "$X/seed_01.mp4", "sheet": "e/seed_01_sheet.jpg", "frame_t": [i * 0.04 for i in range(500)]},
            {"seed": 2, "video": "$X/seed_02.mp4", "sheet": "e/seed_02_sheet.jpg", "n_frames": 300}]
    raws.append({"seed": 3, "video": "$X/seed_03.mp4", "sheet": "e/seed_03_sheet.jpg", "sim_seconds": 10.0})  # older runner
    trials = [{"seed": 0, "success": True, "end_s": 10.0}, {"seed": 1, "success": False, "end_s": 19.96},
              {"seed": 2, "success": True}, {"seed": 3, "success": True, "end_s": 5.0}]
    for r in raws:
        json.dump(r, open(os.path.join(d, "raw", f"seed_{r['seed']:02d}.json"), "w"))
    open(os.path.join(d, "trials.jsonl"), "w").write("".join(json.dumps(t) + "\n" for t in trials))
    p = plan(d, count=lambda path: 301)
    assert p == [("seed_00.mp4", "seed_00_sheet.jpg", 250), ("seed_00_top.mp4", "seed_00_top_sheet.jpg", 250),
                 ("seed_01.mp4", "seed_01_sheet.jpg", None), ("seed_02.mp4", "seed_02_sheet.jpg", 299),
                 ("seed_03.mp4", "seed_03_sheet.jpg", 150)], p
    print("ok")


if __name__ == "__main__":
    _selfcheck() if len(sys.argv) == 1 else main(sys.argv[1], sys.argv[2])
