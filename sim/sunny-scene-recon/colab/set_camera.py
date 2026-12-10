"""Write known PINHOLE intrinsics (a lens calibration) into a COLMAP database's single camera, as a fixed prior.

    python3 set_camera.py DB CAMERAS_TXT     CAMERAS_TXT: a COLMAP cameras.txt with one PINHOLE camera (fx fy cx cy)
    python3 set_camera.py --selftest

Stdlib only (runs on the container's /usr/bin/python3). Sets prior_focal_length = 1 so the mappers trust it.
"""
import sqlite3
import struct
import sys

PINHOLE = 1


def read_cam(path):
    cams = [l.split() for l in open(path) if l.strip() and not l.startswith("#")]
    assert len(cams) == 1 and cams[0][1] == "PINHOLE", f"{path}: need exactly one PINHOLE camera"
    return int(cams[0][2]), int(cams[0][3]), [float(x) for x in cams[0][4:8]]


def set_camera(db, w, h, params):
    c = sqlite3.connect(db)
    rows = list(c.execute("select camera_id, model, width, height from cameras"))
    assert len(rows) == 1, f"{db}: {len(rows)} cameras, expected one (single_camera)"
    cid, model, dw, dh = rows[0]
    assert model == PINHOLE and (dw, dh) == (w, h), f"{db}: camera {model} {dw}x{dh} does not match PINHOLE {w}x{h}"
    c.execute("update cameras set params = ?, prior_focal_length = 1 where camera_id = ?", (struct.pack("4d", *params), cid))
    c.commit()
    got = struct.unpack("4d", c.execute("select params from cameras").fetchone()[0])
    assert list(got) == params
    return cid


def selftest():
    import os
    import tempfile
    d = tempfile.mkdtemp()
    db, txt = os.path.join(d, "db.db"), os.path.join(d, "cameras.txt")
    c = sqlite3.connect(db)
    c.execute("create table cameras (camera_id integer primary key, model integer, width integer, height integer, params blob, prior_focal_length integer)")
    c.execute("insert into cameras values (1, 1, 908, 515, ?, 0)", (struct.pack("4d", 1089.6, 1089.6, 454, 257.5),))
    c.commit()
    open(txt, "w").write("# x\n1 PINHOLE 908 515 541.911 541.618 499.646 231.773\n")
    set_camera(db, *read_cam(txt))
    p, prior = c.execute("select params, prior_focal_length from cameras").fetchone()
    assert struct.unpack("4d", p) == (541.911, 541.618, 499.646, 231.773) and prior == 1
    open(txt, "w").write("1 PINHOLE 905 519 1 1 1 1\n")
    try:
        set_camera(db, *read_cam(txt))
        raise SystemExit("size mismatch not caught")
    except AssertionError:
        pass
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        print("camera", set_camera(sys.argv[1], *read_cam(sys.argv[2])), "set from", sys.argv[2])
