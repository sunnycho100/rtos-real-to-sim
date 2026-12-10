#!/bin/bash
# card 32 on the AWS box CPU, from ~/recon/run: single-camera solves of ETH3D's walked rig sequences with poses.sh's
# recipe (SIFT, exhaustive matching, global_mapper, self-calibrated PINHOLE), scored for scale drift against ground
# truth. No GPU and no ~/LOCK: docker --cpus 2, nice 19, 2 threads (lead's terms). Stops if a manip run takes over
# 13 min, finished or still running (attempts.log start line to exit line, or to now).
cd ~/recon/run; I=c32; L=$I/c32.log; mkdir -p $I; T0=$(date +%s)
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
[ -s $I/code/scale_drift.py ] || { log "C32_SMOKE_FAIL no $I/code/scale_drift.py"; exit 1; }
manip_slow() {
  for f in $(ls -t ~/manip/*/attempts.log 2>/dev/null | head -3); do
    s=$(grep " start " $f | tail -1 | cut -d" " -f1); [ -n "$s" ] || continue
    e=$(awk -v s="$s" '$1 >= s && / exit /' $f | tail -1 | cut -d" " -f1)
    if [ -n "$e" ]; then es=$(date -d "$e" +%s); [ $es -gt $T0 ] || continue; else es=$(date +%s); fi
    d=$(( es - $(date -d "$s" +%s) )); [ $d -gt 780 ] && { echo "$f $d"; return 0; }
  done; return 1; }
col() { docker run --rm --label rtos=c32 --cpus 2 --user $(id -u):$(id -g) -v ~/recon/run:/s -w /s/$I rtos-recon nice -n 19 colmap "$@"; }
py() { docker run --rm --label rtos=c32 --cpus 1 --user $(id -u):$(id -g) -v ~/recon/run:/s -w /s rtos-recon nice -n 19 /opt/3dgrut/.venv/bin/python "$@"; }
( while sleep 60; do r=$(manip_slow) && { docker ps -q --filter label=rtos=c32 | xargs -r docker kill > /dev/null; log "C32_STOPPED manip run slow: $r"; kill $$; exit; }; done ) &
W=$!; trap 'kill $W 2>/dev/null' EXIT
for sc in delivery_area electro forest; do
  R=rig/$sc/rig_calibration_undistorted; O=$I/$sc; mkdir -p $O/sparse $O/txt
  log "$sc start, frames $(ls rig/$sc/images/images_rig_cam4_undistorted | wc -l)"
  col feature_extractor --database_path /s/$O/db.db --image_path /s/rig/$sc/images/images_rig_cam4_undistorted \
    --ImageReader.camera_model PINHOLE --ImageReader.single_camera 1 \
    --FeatureExtraction.use_gpu 0 --FeatureExtraction.num_threads 2 > $O/extract.log 2>&1 || { log "C32_SMOKE_FAIL $sc extract"; exit 1; }
  log "$sc extracted"
  col exhaustive_matcher --database_path /s/$O/db.db \
    --FeatureMatching.use_gpu 0 --FeatureMatching.num_threads 2 > $O/match.log 2>&1 || { log "C32_SMOKE_FAIL $sc match"; exit 1; }
  log "$sc matched"
  col global_mapper --database_path /s/$O/db.db --image_path /s/rig/$sc/images/images_rig_cam4_undistorted \
    --output_path /s/$O/sparse --GlobalMapper.num_threads 2 > $O/map.log 2>&1 || { log "C32_SMOKE_FAIL $sc map"; exit 1; }
  best=""; n=0
  for m in $O/sparse/*/; do k=$(basename $m); mkdir -p $O/txt/$k
    col model_converter --input_path /s/$O/sparse/$k --output_path /s/$O/txt/$k --output_type TXT > /dev/null 2>&1 \
      || { log "C32_SMOKE_FAIL $sc convert $k"; exit 1; }
    c=$(grep -v '^#' $O/txt/$k/images.txt | awk 'NR % 2 == 1 && NF >= 10' | wc -l)  # as poses.sh
    [ $c -gt $n ] && { n=$c; best=$k; }; done
  log "$sc mapped: models $(ls $O/sparse | wc -l), largest $best registered $n"
  [ -n "$best" ] || { log "C32_SMOKE_FAIL $sc no model"; exit 1; }
  py /s/$I/code/scale_drift.py /s/$R/images.txt /s/$O/txt/$best/images.txt cam4 /s/$O/drift.json > $O/score.log 2>&1
  [ -s $O/drift.json ] || { log "C32_SCORE_FAIL $sc"; tail -3 $O/score.log >> $L; exit 1; }
  tail -1 $O/score.log >> $L
done
py - <<'PY' >> $L 2>&1
import json
r = {}
for sc in ("delivery_area", "electro", "forest"):
    d = json.load(open(f"/s/c32/{sc}/drift.json"))
    d["usable"] = d["n_matched"] >= 0.9 * d["n_gt"]
    d["over"] = d["local_scale_spread"] > max(0.002, d["null_p95"])  # card: over the rule and over the noise null
    d["spread_20m"] = d["local_scale_spread"] * 20 / d["path_m"]  # declared linear extrapolation
    d["over_20m"] = d["spread_20m"] > max(0.002, d["null_p95"])
    r[sc] = d
use = [k for k, v in r.items() if v["usable"]]
over = [k for k in use if r[k]["over"]]
over20 = [k for k in use if r[k]["over_20m"]]
rule = ("smoke_fail_fewer_than_2_usable" if len(use) < 2 else
        "drift_over_rule" if len(over) >= 2 else "no_evidence_against_rule" if not over else "mixed")
json.dump({"scenes": r, "usable": use, "over_0.2pct": over, "over_0.2pct_at_20m": over20, "rule": rule,
           "rule_20m": "holds_to_12m_not_shown_at_20m" if rule != "drift_over_rule" and len(over20) >= 2 else None},
          open("/s/c32/c32_summary.json", "w"), indent=1)
print("RULE", rule, "usable", use, "over", over, "over20", over20,
      {k: [round(r[k][m] * 100, 3) for m in ("local_scale_spread", "null_p95")] for k in r})
PY
rc=$?
[ $rc -eq 0 ] && [ -s $I/c32_summary.json ] || { log "C32_SCORE_FAIL summary rc $rc"; exit 1; }
grep -q "RULE smoke_fail" $L && log "C32_SMOKE_FAIL fewer than 2 usable scenes" || log "C32_DONE"
