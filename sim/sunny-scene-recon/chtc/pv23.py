import json, numpy as np
from PIL import Image
R = "/scratch/"
arms = {"c07": "r5_cap3m", "c12": "r5_cap3m_s2", "pp1": "r5_cap3m_ppisp", "pp2": "r5_cap3m_ppisp_s2"}
J = {k: json.load(open(f"{R}{v}/heldout/heldout.json"))["views"] for k, v in arms.items()}
out = []
for i, v in enumerate(J["c07"]):
    real = np.asarray(Image.open(f"{R}r5_cap3m/heldout/real_{i}.png"), float)
    rend = np.asarray(Image.open(f"{R}r5_cap3m/heldout/render_{i}.png"), float)
    gap = float(np.log2(real.mean() / rend.mean()))  # stops the plain render is off from the photo
    row = {"view": v["view"], "brightness_gap_stops_c07": round(gap, 3)}
    for k in arms: row[f"lpips_{k}"] = round(J[k][i]["lpips"], 4); assert J[k][i]["view"] == v["view"]
    row["gain"] = round((row["lpips_c07"] + row["lpips_c12"] - row["lpips_pp1"] - row["lpips_pp2"]) / 2, 4)
    out.append(row)
g = np.array([r["gain"] for r in out]); b = np.abs([r["brightness_gap_stops_c07"] for r in out])
res = {"views": out, "spearman_gain_vs_abs_gap": None}
from scipy.stats import spearmanr
res["spearman_gain_vs_abs_gap"] = round(float(spearmanr(g, b).correlation), 3)
print(json.dumps(res, indent=1))
