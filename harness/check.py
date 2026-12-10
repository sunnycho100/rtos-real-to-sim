"""Evidence checks for RTOS experiments (docs/architecture-v2.md section 5).

  python harness/check.py card DIR      card locked before the run, sealed files match main, result backed by metrics
  python harness/check.py run DIR       trials.jsonl agrees with metrics.json, videos exist, judge agrees with predicates
  python harness/check.py report FILE   every number under '## <card id>' is in that card's metrics.json or card.json
  python harness/check.py               self-check

An experiment is experiments/<division>/<id>/ with card.json (committed once, before the run),
metrics.json (written by the eval script), result.json, evidence/. Exit 1 on any problem.
"""
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))
CARD_FIELDS = ("id", "division", "kind", "hypothesis", "change", "baseline", "metric",
               "predicted", "decision_rule", "budget", "license")
OK_LICENSES = {"Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "BSD", "none"}
VERDICTS = {"supported", "falsified", "inconclusive"}


def _git(root, *args):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load(path):
    with open(path) as f:
        return json.load(f)


def resolve(path, root=ROOT):
    """Repo-relative path, or one under $RTOS_ARTIFACTS written as '$RTOS_ARTIFACTS/...'."""
    if path.startswith("$RTOS_ARTIFACTS/"):
        return os.path.join(ARTIFACTS, path[len("$RTOS_ARTIFACTS/"):])
    return os.path.join(root, path)


def _close(a, b):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)


def _locks(root):
    """Card ids whose lock was verified before the 2026-12-08 history squash (harness/locks.txt)."""
    p = os.path.join(root, "harness", "locks.txt")
    if not os.path.isfile(p):
        return set()
    return {ln.strip() for ln in open(p) if ln.strip() and not ln.startswith("#")}


def card_problems(d, root=ROOT, main_ref="main"):
    rel = os.path.relpath(d, root)
    card = _load(os.path.join(d, "card.json"))
    cid = card.get("id", rel)
    out = [f"{cid}: card.json missing {k}" for k in CARD_FIELDS if k not in card]

    squashed = cid in _locks(root)
    card_commits = (_git(root, "log", "--format=%H", "--", f"{rel}/card.json") or "").split()
    if not card_commits:
        out.append(f"{cid}: card.json is not committed (commit it before the run)")
    elif len(card_commits) > 1 and not squashed:
        out.append(f"{cid}: card.json was edited after its first commit")
    m_path = os.path.join(d, "metrics.json")
    m_commits = (_git(root, "log", "--format=%H", "--", f"{rel}/metrics.json") or "").split()
    if card_commits and m_commits and not squashed:
        first_m, c = m_commits[-1], card_commits[-1]
        before = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", c, first_m]).returncode == 0
        if first_m == c or not before:
            out.append(f"{cid}: metrics.json was committed with or before card.json")

    for path, sha in (card.get("sealed_sha256") or {}).items():
        blob = subprocess.run(["git", "-C", root, "show", f"{main_ref}:{path}"], capture_output=True).stdout
        if hashlib.sha256(blob).hexdigest() != sha:
            out.append(f"{cid}: sealed {path} differs from {main_ref}")
        elif not os.path.isfile(os.path.join(root, path)) or _sha(os.path.join(root, path)) != sha:
            out.append(f"{cid}: working copy of sealed {path} differs from {main_ref}")

    lic = card.get("license") or {}
    nc = [k for k, v in lic.items() if v not in OK_LICENSES and v != "NC-internal"]
    out += [f"{cid}: license of {k} is {lic[k]!r}, not Apache, MIT, BSD or NC-internal" for k in nc]

    r_path = os.path.join(d, "result.json")
    if not os.path.isfile(r_path):
        return out
    if not os.path.isfile(m_path):
        result = _load(r_path)
        sup = result.get("superseded_by")
        if not sup:
            return out + [f"{cid}: result.json without metrics.json"]
        # A card replaced before any trial ran: no metrics, decision drop, verdict inconclusive, replacement exists.
        sup = [sup] if isinstance(sup, str) else sup
        missing = [x for x in sup if not glob.glob(os.path.join(root, "experiments", "*", x, "card.json"))]
        if missing:
            out.append(f"{cid}: superseded_by names no card: {missing}")
        if result.get("decision") != "drop" or result.get("verdict") != "inconclusive":
            out.append(f"{cid}: a superseded card must have decision drop and verdict inconclusive")
        return out
    metrics, result = _load(m_path), _load(r_path)
    for k, v in (result.get("observed") or {}).items():
        if not _close(v, metrics.get(k)):
            out.append(f"{cid}: observed {k}={v} but metrics.json has {metrics.get(k)}")
    if result.get("verdict") not in VERDICTS:
        out.append(f"{cid}: verdict must be one of {sorted(VERDICTS)}")
    if result.get("decision") not in ("keep", "drop"):
        out.append(f"{cid}: decision must be keep or drop")
    ev = result.get("evidence") or []
    if not ev:
        out.append(f"{cid}: no evidence")
    for e in ev:
        p = resolve(e["path"], root)
        if not os.path.exists(p):
            out.append(f"{cid}: evidence missing: {e['path']}")
        elif e.get("sha256") and os.path.isfile(p) and _sha(p) != e["sha256"]:
            out.append(f"{cid}: evidence sha256 mismatch: {e['path']}")
    if card.get("division") == "recon" and card.get("kind") == "method":
        critic = result.get("critic") or {}
        for k in ("before", "after"):
            if not critic.get(k) or not os.path.isfile(os.path.join(root, critic[k])):
                out.append(f"{cid}: recon method card needs critic.{k} note")
    if result.get("handoff") and any(v == "NC-internal" for v in lic.values()):
        out.append(f"{cid}: an NC-internal card cannot hand off")
    return out


def run_problems(d, root=ROOT):
    rel = os.path.relpath(d, root)
    m_path = os.path.join(d, "metrics.json")
    if os.path.exists(m_path) and not os.path.exists(os.path.join(d, "trials.jsonl")) and "n_success" not in _load(m_path):
        return []  # ponytail: a measurement card (no rollouts, so no n_success) has no trials; the run check does not apply
    for need in ("metrics.json", "trials.jsonl"):  # report, don't crash (probe cards have no trials.jsonl: run check does not apply)
        if not os.path.exists(os.path.join(d, need)):
            return [f"{rel}: no {need}"]
    metrics = _load(os.path.join(d, "metrics.json"))
    with open(os.path.join(d, "trials.jsonl")) as f:
        trials = [json.loads(line) for line in f if line.strip()]
    out = []
    n, n_succ = len(trials), sum(1 for t in trials if all((t.get("predicates") or {"_": False}).values()))
    if metrics.get("n_trials") != n:
        out.append(f"{rel}: metrics n_trials={metrics.get('n_trials')} but trials.jsonl has {n}")
    if metrics.get("n_success") != n_succ:
        out.append(f"{rel}: metrics n_success={metrics.get('n_success')} but predicates give {n_succ}")
    if n and not _close(metrics.get("success_rate"), n_succ / n):
        out.append(f"{rel}: success_rate {metrics.get('success_rate')} != {n_succ}/{n}")
    for t in trials:
        if bool(t.get("success")) != all((t.get("predicates") or {"_": False}).values()):
            out.append(f"{rel}: seed {t.get('seed')} success flag disagrees with its predicates")
        for k in ("video", "sheet"):
            if not t.get(k) or not os.path.exists(resolve(t[k], root)):
                out.append(f"{rel}: seed {t.get('seed')} {k} missing: {t.get(k)}")
    judged = [t for t in trials if "success_by_video" in (t.get("judge") or {})]
    if judged:
        disagree = [t.get("seed") for t in judged
                    if t["judge"]["success_by_video"] != all(t["predicates"].values())]
        if len(judged) - len(disagree) < math.ceil(0.9 * len(judged)):
            out.append(f"{rel}: video judge disagrees on seeds {disagree} (needs 90% agreement)")
    return out


NUM = re.compile(r"(?<![\w.\-])(\d+(?:\.\d+)?)(%?)")


def _numbers(obj, acc):
    if isinstance(obj, bool):
        return acc
    if isinstance(obj, (int, float)):
        acc.add(float(obj))
    elif isinstance(obj, str):
        acc.update(float(m.group(1)) for m in NUM.finditer(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _numbers(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            _numbers(v, acc)
    return acc


def _matches(token, pct, known):
    dec = len(token.split(".")[1]) if "." in token else 0
    x = float(token)
    for v in known:
        if round(v, dec) == x or (pct and round(v * 100, dec) == x):
            return True
    return False


def report_problems(path, root=ROOT):
    with open(path) as f:
        text = f.read()
    out = []
    for block in re.split(r"(?m)^## ", text)[1:]:
        head, _, body = block.partition("\n")
        cid = head.split()[0] if head.split() else ""
        dirs = glob.glob(os.path.join(root, "experiments", "*", cid))
        if not dirs:
            out.append(f"{cid}: no experiments/*/{cid} folder")
            continue
        known = set()
        for name in ("card.json", "metrics.json"):
            p = os.path.join(dirs[0], name)
            if os.path.isfile(p):
                _numbers(_load(p), known)
        body = re.sub(r"`[^`]*`", "", body)  # paths and commands are not claims
        bad = [m.group(0) for m in NUM.finditer(body) if not _matches(m.group(1), m.group(2), known)]
        if bad:
            out.append(f"{cid}: numbers not in card.json or metrics.json: {', '.join(bad)}")
    return out


def _main(cmd, targets):
    fn = {"card": card_problems, "run": run_problems, "report": report_problems}.get(cmd)
    if not fn:
        raise SystemExit(__doc__)
    bad = 0
    for t in targets:
        problems = fn(os.path.abspath(t))
        bad += bool(problems)
        print(("FAIL " if problems else "ok ") + t)
        for p in problems:
            print("  " + p)
    return 1 if bad else 0


def _selfcheck():
    import tempfile
    root = tempfile.mkdtemp()
    g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@t"), g("config", "user.name", "t")
    os.makedirs(os.path.join(root, "sim"))
    with open(os.path.join(root, "sim", "eval.py"), "w") as f:
        f.write("print(1)\n")
    d = os.path.join(root, "experiments", "recon", "20261208-01-prior")
    os.makedirs(os.path.join(d, "evidence"))
    card = {"id": "20261208-01-prior", "division": "recon", "kind": "probe", "date": "2026-12-08",
            "hypothesis": "h", "change": "c", "baseline": {"card": None, "holes": 0.30},
            "metric": {"name": "holes", "n_trials": 1}, "predicted": {"value": 0.08, "low": 0.04, "high": 0.12},
            "decision_rule": "keep if holes at most 0.10", "budget": {"gpu_minutes": 15, "where": "colab_l4"},
            "license": {"moge2": "MIT"}, "sealed_sha256": {"sim/eval.py": _sha(os.path.join(root, "sim", "eval.py"))}}
    w = lambda name, obj: json.dump(obj, open(os.path.join(d, name), "w"))
    w("card.json", card)
    assert any("not committed" in p for p in card_problems(d, root))
    g("add", "-A"), g("commit", "-qm", "card")
    assert card_problems(d, root) == [], card_problems(d, root)
    w("metrics.json", {"holes": 0.07, "psnr": 23.04})
    open(os.path.join(d, "evidence", "a.jpg"), "w").close()
    w("result.json", {"observed": {"holes": 0.07}, "verdict": "supported", "decision": "keep",
                      "evidence": [{"path": "experiments/recon/20261208-01-prior/evidence/a.jpg"}]})
    assert card_problems(d, root) == [], card_problems(d, root)
    g("add", "-A"), g("commit", "-qm", "run")
    assert card_problems(d, root) == []
    # a number typed by hand that the run never produced
    w("result.json", {"observed": {"holes": 0.05}, "verdict": "supported", "decision": "keep",
                      "evidence": [{"path": "experiments/recon/20261208-01-prior/evidence/a.jpg"}]})
    assert any("metrics.json has 0.07" in p for p in card_problems(d, root))
    # editing the card after the run
    card["predicted"]["value"] = 0.07
    w("card.json", card)
    g("add", "-A"), g("commit", "-qm", "edit")
    assert any("edited after" in p for p in card_problems(d, root))
    # sealed file changed on the branch
    with open(os.path.join(root, "sim", "eval.py"), "a") as f:
        f.write("# tweak\n")
    assert any("working copy of sealed" in p for p in card_problems(d, root))
    # metrics committed together with the card
    d2 = os.path.join(root, "experiments", "recon", "20261208-02-same")
    os.makedirs(d2)
    json.dump(dict(card, id="20261208-02-same", sealed_sha256={}), open(os.path.join(d2, "card.json"), "w"))
    json.dump({"holes": 0.1}, open(os.path.join(d2, "metrics.json"), "w"))
    g("add", "-A"), g("commit", "-qm", "both")
    assert any("with or before" in p for p in card_problems(d2, root))
    # superseded before any trial ran
    d3 = os.path.join(root, "experiments", "recon", "20261208-03-old")
    os.makedirs(d3)
    json.dump(dict(card, id="20261208-03-old", sealed_sha256={}, license={"moge2": "MIT"}), open(os.path.join(d3, "card.json"), "w"))
    g("add", "-A"), g("commit", "-qm", "old card")
    json.dump({"verdict": "inconclusive", "decision": "drop", "superseded_by": "20261208-02-same"},
              open(os.path.join(d3, "result.json"), "w"))
    assert card_problems(d3, root) == [], card_problems(d3, root)
    json.dump({"verdict": "inconclusive", "decision": "drop", "superseded_by": "nope"}, open(os.path.join(d3, "result.json"), "w"))
    assert any("names no card" in p for p in card_problems(d3, root))
    json.dump({"verdict": "supported", "decision": "keep"}, open(os.path.join(d3, "result.json"), "w"))
    assert any("without metrics.json" in p for p in card_problems(d3, root))
    # NC licence
    json.dump(dict(card, license={"pgsr": "CC-BY-NC"}), open(os.path.join(d2, "card.json"), "w"))
    assert any("not Apache" in p for p in card_problems(d2, root))

    # run check
    r = os.path.join(root, "experiments", "manip", "run1")
    os.makedirs(r)
    open(os.path.join(r, "v.mp4"), "w").close()
    lines = [{"seed": s, "success": s < 18, "predicates": {"in_zone": s < 18, "released": True},
              "video": "experiments/manip/run1/v.mp4", "sheet": "experiments/manip/run1/v.mp4",
              "judge": {"success_by_video": s < 18}} for s in range(20)]
    with open(os.path.join(r, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in lines))
    json.dump({"n_trials": 20, "n_success": 18, "success_rate": 0.9}, open(os.path.join(r, "metrics.json"), "w"))
    assert run_problems(r, root) == [], run_problems(r, root)
    json.dump({"n_trials": 20, "n_success": 19, "success_rate": 0.95}, open(os.path.join(r, "metrics.json"), "w"))
    assert len(run_problems(r, root)) == 2
    for x in lines[:3]:
        x["judge"]["success_by_video"] = not x["judge"]["success_by_video"]
    with open(os.path.join(r, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in lines))
    json.dump({"n_trials": 20, "n_success": 18, "success_rate": 0.9}, open(os.path.join(r, "metrics.json"), "w"))
    assert any("judge disagrees on seeds [0, 1, 2]" in p for p in run_problems(r, root))

    os.remove(os.path.join(r, "trials.jsonl"))
    assert run_problems(r, root) == [f"{os.path.relpath(r, root)}: no trials.jsonl"]  # a rollout card still needs its trials
    json.dump({"n_trials": 8, "median_abs": 0.003}, open(os.path.join(r, "metrics.json"), "w"))
    assert run_problems(r, root) == []  # a measurement card passes

    # report check
    rep = os.path.join(root, "r.md")
    with open(rep, "w") as f:
        f.write("# recon\n\n## 20261208-01-prior\nholes 0.07 (baseline 0.30, budget 15 min), PSNR 23.0, "
                "7% holes, ran `python sim/eval.py --steps 7000`\n")
    assert report_problems(rep, root) == [], report_problems(rep, root)
    with open(rep, "a") as f:
        f.write("also LPIPS 0.19\n")
    assert any("0.19" in p for p in report_problems(rep, root))
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _selfcheck()
    else:
        sys.exit(_main(sys.argv[1], sys.argv[2:]))
