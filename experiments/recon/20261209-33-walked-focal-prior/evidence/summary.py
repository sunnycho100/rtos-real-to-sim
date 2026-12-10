import json, os
S3 = 3 ** 0.5
sc = ("delivery_area", "electro", "forest")
def load(s, a):
    p = f"/s/c33/{s}/{a}.json"
    return json.load(open(p)) if os.path.exists(p) else None
def valid(d):
    return bool(d) and d["n_matched"] >= 0.9 * d["n_gt"] and d["ate_m"] < 0.1 and d["sigma_m"] * S3 < 0.05
r = {s: {a: load(s, a) for a in ("S", "K1", "K2", "V1", "V2")} for s in sc}
for s in sc:
    for a, d in r[s].items():
        if d: d["valid"] = valid(d)
control = all(not valid(r[s]["S"]) for s in ("delivery_area", "electro"))
both = lambda s, k: valid(r[s][k + "1"]) and valid(r[s][k + "2"])
k_ok, v_ok = [s for s in sc if both(s, "K")], [s for s in sc if both(s, "V")]
readable = [s for s in k_ok if all(r[s][a]["null_p95"] < 0.002 for a in ("K1", "K2"))]
over = lambda d, x: x > max(0.002, d["null_p95"])
k_over = [s for s in readable if all(over(r[s][a], r[s][a]["local_scale_spread"]) for a in ("K1", "K2"))]
k_over20 = [s for s in readable if all(over(r[s][a], r[s][a]["local_scale_spread"] * 20 / r[s][a]["path_m"]) for a in ("K1", "K2"))]
k_same = [s for s in sc if r[s]["K1"] and r[s]["K2"] and r[s]["K1"]["ate_m"] == r[s]["K2"]["ate_m"]]
drift = ("control_failed" if not control else "too_few_valid" if len(k_ok) < 2 else
         "too_noisy_to_test" if len(readable) < 2 else
         "drift_over_rule" if len(k_over) >= 2 else "no_evidence_against_rule" if not k_over else "mixed")
dslr = {a: load("dslr", a) for a in ("N", "V", "K")}
out = {"scenes": r, "control_reproduces_c32": control, "K_valid_both_runs": k_ok, "V_valid_both_runs": v_ok,
       "K_readable": readable, "adopt_K": len(k_ok) >= 2, "adopt_V": len(v_ok) >= 2, "K_over": k_over,
       "K_over_20m": k_over20, "K_runs_identical": k_same, "drift_rule": drift,
       "rule_20m": "holds_to_12m_not_shown_at_20m" if drift in ("no_evidence_against_rule", "mixed") and len(k_over20) >= 2 else None,
       "card04_dslr_check": {a: (None if d is None else {k: d[k] for k in ("n_matched", "n_gt", "ate_m", "median_err_m")}) for a, d in dslr.items()}}
json.dump(out, open("/s/c33/c33_summary.json", "w"), indent=1)
print("RULE", drift, "control", control, "K_ok", k_ok, "V_ok", v_ok, "readable", readable, "K_over", k_over, "K_over20", k_over20,
      "K_same", k_same, "dslr", out["card04_dslr_check"])
