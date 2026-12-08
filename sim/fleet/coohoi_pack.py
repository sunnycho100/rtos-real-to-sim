"""One CooHOI pair-carry trial into the run package: video, 12-frame contact sheet and raw record.

  python sim/fleet/coohoi_pack.py <card dir> <seed> <frames dir> <play.py --out json>
Writes <card dir>/raw/seed_NN.json and <card dir>/evidence/seed_NN_sheet.jpg, and seed_NN.mp4 under
$FLEET_ARTIFACTS_OUT/<card id>/ (copied to $RTOS_ARTIFACTS/evidence/<card id>/ by the fetch step). Score with
sim/fleet/score_coohoi.py. Runs where the frames are (the AWS box); needs ffmpeg and PIL.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_fleet import sheet_index, write_sheet  # noqa: E402


class _Lazy(list):
    """len() of all frames, but only the sheet's frames loaded."""

    def __init__(self, paths, loaded):
        super().__init__(paths)
        self.loaded = loaded

    def __getitem__(self, i):
        return self.loaded[i]


def pack(card_dir, seed, frames_dir, play_json):
    cid, tag = os.path.basename(os.path.abspath(card_dir)), f"seed_{seed:02d}"
    rows = json.load(open(play_json))
    assert len(rows) == 1, f"one episode per trial, got {len(rows)}"
    frames = sorted(glob.glob(os.path.join(frames_dir, "frame_*.png")))
    assert len(frames) >= 30, f"only {len(frames)} frames in {frames_dir}: no video, no trial"
    # count all-black frames and refuse the seed above 1% (lead rule after card 20261208-17, where the async viewport
    # capture dropped 5 to 19%); a few below that hold the previous good frame, and the count goes in the raw record
    black, last = 0, None
    for f in frames:
        if Image.open(f).convert("L").getextrema()[1] < 8:
            black += 1
            if last:
                shutil.copyfile(last, f)
        else:
            last = f
    assert black <= 0.01 * len(frames), f"{black} of {len(frames)} frames are black (over 1%): renderer problem, no trial"
    art = os.path.join(os.environ["FLEET_ARTIFACTS_OUT"], cid)
    os.makedirs(art, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "30", "-i", os.path.join(frames_dir, "frame_%05d.png"),
                    "-vf", "scale=960:-2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                    os.path.join(art, f"{tag}.mp4")], check=True)
    # the episode ends the step CooHOI's success is judged, so the rule's event frame is the last one
    need = sorted(set(sheet_index(len(frames))))
    imgs = {i: Image.open(frames[i]) for i in need}
    write_sheet(_Lazy(frames, imgs),
                os.path.join(card_dir, "evidence", f"{tag}_sheet.jpg"))
    raw = {"seed": seed, "episode": rows[0], "n_frames": len(frames), "black_frames_held": black, "backend": os.environ.get("FLEET_BACKEND"),
           "commit": os.environ.get("FLEET_COMMIT"), "env_sha256": os.environ.get("FLEET_ENV_SHA"),
           "video": f"$RTOS_ARTIFACTS/evidence/{cid}/{tag}.mp4",
           "sheet": f"experiments/fleet/{cid}/evidence/{tag}_sheet.jpg"}
    os.makedirs(os.path.join(card_dir, "raw"), exist_ok=True)
    json.dump(raw, open(os.path.join(card_dir, "raw", f"{tag}.json"), "w"), indent=1)
    return raw


if __name__ == "__main__":
    d, s, fr, pj = sys.argv[1:5]
    print(json.dumps(pack(d, int(s), fr, pj)))
