"""Contact sheet for the blind video judge, built by rule (division rule, main 9fb4acd): 8 frames evenly spaced over the
trial plus 4 around the first step the success predicate turns true (the last 4 frames on a failed trial).

  python contact_sheet.py VIDEO OUT_JPG [--success-step K]      (K = video frame where the predicate first holds; omit = failed)
  python contact_sheet.py selftest

Shared copy (from rnd card 09); every division imports it from harness/. Rule details fixed here so no one picks
frames after watching: even frames cover frames 1 .. n-1 (frame 0 is the reset frame, often black); event frames are
K-8, K-4, K, K+4 (about 0.27 s apart at 30 fps, so the approach and the result are both in), clamped to the video and
merged with the even frames; tiles are in time order and labelled only with their frame index, so the judge cannot tell
which frames the predicate chose.
"""
import argparse

import cv2
import numpy as np


def pick_frames(n, success_step=None, n_even=8):
    even = np.linspace(1, n - 1, n_even).round().astype(int).tolist()
    if success_step is None:
        event = [n - 4, n - 3, n - 2, n - 1]
    else:
        event = [success_step + d for d in (-8, -4, 0, 4)]
    picked = sorted({min(max(i, 0), n - 1) for i in even + event})
    i = 2  # fill back to 12 with extra even frames if clamping merged some
    while len(picked) < n_even + 4 and i < n:
        if i not in picked:
            picked.append(i)
            picked.sort()
        i += max(1, n // 50)
    return picked[: n_even + 4]


def build(video, out, success_step=None, tile_w=480):
    cap = cv2.VideoCapture(video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    for i in pick_frames(n, success_step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if not ok:
            f = np.zeros((int(tile_w * 9 / 16), tile_w, 3), np.uint8)
        f = cv2.resize(f, (tile_w, int(tile_w * f.shape[0] / f.shape[1])))
        cv2.putText(f, f"{i}/{n - 1}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2, cv2.LINE_AA)
        frames.append(f)
    rows = [np.concatenate(frames[r * 4:(r + 1) * 4], 1) for r in range(3)]
    cv2.imwrite(out, np.concatenate(rows, 0), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return pick_frames(n, success_step)


def selftest():
    assert pick_frames(300, 21) == sorted(pick_frames(300, 21)) and len(pick_frames(300, 21)) == 12
    p = pick_frames(300, 21)
    assert {13, 17, 21, 25} <= set(p) and 1 in p and 299 in p, p
    assert {296, 297, 298, 299} <= set(pick_frames(300, None))
    assert len(pick_frames(300, 2)) == 12  # event clamped at the start still yields 12 tiles
    print("selftest ok", p)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser()
        ap.add_argument("video")
        ap.add_argument("out")
        ap.add_argument("--success-step", type=int)
        a = ap.parse_args()
        print(build(a.video, a.out, a.success_step))
