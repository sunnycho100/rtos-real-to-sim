"""The video frame a contact sheet centres on (division rule, docs/divisions/README.md; sheet built by harness/contact_sheet.py).

success_frame(success, per_frame) -> first video frame whose one-tick predicates (every sealed predicate except
hold_window, evaluated on that frame's state alone) all hold, on a trial that succeeded; None on a failed trial,
so the sheet ends with the trial's last 4 frames.
"""


def success_frame(success, per_frame):
    if success:
        for i, p in enumerate(per_frame):
            if all(v for name, v in p.items() if name != "hold_window"):
                return i
    return None


if __name__ == "__main__":
    f = [{"hold_window": False, "in_zone": False}, {"hold_window": False, "in_zone": True}, {"hold_window": True, "in_zone": True}]
    assert success_frame(True, f) == 1 and success_frame(False, f) is None and success_frame(True, f[:1]) is None
    print("ok")
