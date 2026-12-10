#!/bin/bash
# card 33 on the AWS box CPU, from ~/recon/run: card 32's single-camera solves of ETH3D's walked rig sequences again,
# reusing its matched databases, in three arms per scene: S (card 32's self-calibrated global_mapper, the control),
# K (poses.sh with CALIB = ETH3D's cam4 intrinsics, the board-calibration stand-in), V (poses.sh with
# view_graph_calibrator, no ground truth). K and V run twice. Then card 04's check: delivery_area's 44 DSLR photos at
# 1920 px (the 11-26 compare_splat recipe) with no prior (N), V and K, once each, reported only.
# Starts after manip's card logs "all done"; no GPU, no ~/LOCK, docker --cpus 2, nice 19, 2 threads where COLMAP
# takes them. Stops if a manip run takes over 13 min.
cd ~/recon/run; I=c33; L=$I/c33.log; mkdir -p $I
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
fail() { log "C33_SMOKE_FAIL $*"; exit 1; }
MC=~/manip/20261209-20-predictivity-collider-axis.log
log "waiting for manip's card"; until grep -q "all done" $MC 2>/dev/null; do sleep 120; done; T0=$(date +%s); log "manip done, start; disk $(df -h ~ | tail -1 | awk '{print $4}') free"
for f in scale_drift.py poses.sh set_camera.py; do [ -s $I/code/$f ] || fail "no $I/code/$f"; done
for sc in delivery_area electro forest; do [ -s c32/$sc/db.db ] || fail "no c32/$sc/db.db"; done
manip_slow() {
  for f in $(ls -t ~/manip/*/attempts.log 2>/dev/null | head -3); do
    s=$(grep " start " $f | tail -1 | cut -d" " -f1); [ -n "$s" ] || continue
    e=$(awk -v s="$s" '$1 >= s && / exit /' $f | tail -1 | cut -d" " -f1)
    if [ -n "$e" ]; then es=$(date -d "$e" +%s); [ $es -gt $T0 ] || continue; else es=$(date +%s); fi
    d=$(( es - $(date -d "$s" +%s) )); [ $d -gt 780 ] && { echo "$f $d"; return 0; }
  done; return 1; }
dk() { docker run --rm --label rtos=c33 --cpus 2 --user $(id -u):$(id -g) -v ~/recon/run:/s -w /s ${DKE:-} rtos-recon nice -n 19 "$@"; }
( while sleep 60; do r=$(manip_slow) && { kill $$; docker ps -q --filter label=rtos=c33 | xargs -r docker kill > /dev/null; log "C33_STOPPED manip run slow: $r"; exit; }; done ) &
W=$!; trap 'kill $W 2>/dev/null' EXIT
score() {  # $1 out dir, $2 arm, $3 model images.txt, $4 ground-truth images.txt, $5 name filter
  dk /opt/3dgrut/.venv/bin/python /s/$I/code/scale_drift.py /s/$4 /s/$3 $5 /s/$1/$2.json > $1/$2.score.log 2>&1
  [ -s $1/$2.json ] && log "$sc $2 $(tail -1 $1/$2.score.log)" || log "$sc $2 score failed: $(tail -1 $1/$2.score.log)"; }
dbcam() {  # camera and two-view configs of a database, one line
  dk python3 -c "import sqlite3,struct;c=sqlite3.connect('/s/$1');r=c.execute('select params,prior_focal_length from cameras').fetchone();print('camera',[round(x,2) for x in struct.unpack('%dd'%(len(r[0])//8),r[0])],'prior',r[1],'configs',list(c.execute('select config,count(*) from two_view_geometries group by config')))"; }
global_raw() {  # $1 dir with db.db, $2 image path: card 32's command, largest model to $1/txt/best
  mkdir -p $1/sparse $1/txt
  dk colmap global_mapper --database_path /s/$1/db.db --image_path /s/$2 --output_path /s/$1/sparse --GlobalMapper.num_threads 2 > $1/map.log 2>&1 || log "$sc $(basename $1) map failed"
  local best="" n=0 k c
  for m in $1/sparse/*/; do [ -d $m ] || continue; k=$(basename $m); mkdir -p $1/txt/$k
    dk colmap model_converter --input_path /s/$1/sparse/$k --output_path /s/$1/txt/$k --output_type TXT > /dev/null 2>&1
    c=$(grep -v '^#' $1/txt/$k/images.txt | awk 'NR % 2 == 1 && NF >= 10' | wc -l); [ $c -gt $n ] && { n=$c; best=$k; }; done
  [ -n "$best" ] && ln -sfn $best $1/txt/best; }
arm_poses() {  # $1 arm dir, $2 image source dir, $3 source db, $4 calib or empty
  rm -rf $1; mkdir -p $1/sfm && cp -al $2 $1/images && cp $3 $1/sfm/db.db && touch $1/sfm/matched || fail "$sc $(basename $1) setup"
  local E=""; [ -n "$4" ] && E="-e CALIB=/s/$4"
  DKE="-e NT=2 -e PY=python3 $E" dk bash /s/$I/code/poses.sh /s/$1 > $1/poses.log 2>&1 || log "$sc $(basename $1) poses.sh exit $?: $(tail -1 $1/poses.log)"
  log "$sc $(basename $1) prior warning $(grep -c 'prior focal lengths' $1/poses.log); $(grep -m1 'Marked .* image pairs as invalid' $1/poses.log | sed 's/.*Marked/marked/'); $(dbcam $1/sfm/db.db)"
  rm -f $1/sfm/db.db; }
log "forest: resume exhaustive matching"
dk colmap exhaustive_matcher --database_path /s/c32/forest/db.db --FeatureMatching.use_gpu 0 --FeatureMatching.num_threads 2 \
  > $I/forest_match.log 2>&1 || fail "forest match"
log "forest matched"
for sc in delivery_area electro forest; do
  R=rig/$sc/rig_calibration_undistorted; O=$I/$sc; rm -rf $O; mkdir -p $O; IM=rig/$sc/images/images_rig_cam4_undistorted
  cid=$(grep cam4 $R/images.txt | head -1 | awk '{print $9}')
  awk -v c=$cid '$1==c' $R/cameras.txt > $O/calib.txt; log "$sc calib $(cat $O/calib.txt); c32 db $(dbcam c32/$sc/db.db)"
  mkdir -p $O/S && cp c32/$sc/db.db $O/S/db.db || fail "$sc S setup"
  global_raw $O/S $IM
  [ -e $O/S/txt/best ] && score $O S $O/S/txt/best/images.txt $R/images.txt cam4 || log "$sc S no model"
  rm -f $O/S/db.db
  for arm in K1 K2 V1 V2; do
    case $arm in K*) cal=$O/calib.txt;; *) cal="";; esac
    arm_poses $O/$arm $IM c32/$sc/db.db "$cal"
    [ -s $O/$arm/sparse/0/images.txt ] && score $O $arm $O/$arm/sparse/0/images.txt $R/images.txt cam4 || log "$sc $arm no model"
    rm -rf $O/$arm/images $O/$arm/images_raw
  done
done
# card 04 check: the 11-26 recipe on delivery_area's DSLR photos
sc=dslr; O=$I/dslr; rm -rf $O; mkdir -p $O/img; G=eth3d/delivery_area/dslr_calibration_undistorted
dk /opt/3dgrut/.venv/bin/python -c "
from PIL import Image; from pathlib import Path
src, dst = Path('/s/eth3d/delivery_area/images/dslr_images_undistorted'), Path('/s/$O/img')
for p in sorted(src.glob('*.JPG')):
    im = Image.open(p); s = 1920 / max(im.size)
    im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).save(dst / p.name, quality=95)
c = [l.split() for l in open('/s/$G/cameras.txt') if l.strip() and not l.startswith('#')][0]
w, h = int(c[2]), int(c[3]); s = 1920 / max(w, h); fx, fy, cx, cy = map(float, c[4:8])
open('/s/$O/calib.txt', 'w').write(f'1 PINHOLE {round(w * s)} {round(h * s)} {fx * s} {fy * s} {(cx + 0.5) * s - 0.5} {(cy + 0.5) * s - 0.5}\n')
" > $O/prep.log 2>&1 || fail "dslr resize"
log "dslr $(ls $O/img | wc -l) photos, calib $(cat $O/calib.txt)"
mkdir -p $O/N
dk colmap feature_extractor --database_path /s/$O/N/db.db --image_path /s/$O/img --ImageReader.camera_model PINHOLE --ImageReader.single_camera 1 \
  --FeatureExtraction.use_gpu 0 --FeatureExtraction.num_threads 2 > $O/extract.log 2>&1 || fail "dslr extract"
dk colmap exhaustive_matcher --database_path /s/$O/N/db.db --FeatureMatching.use_gpu 0 --FeatureMatching.num_threads 2 > $O/match.log 2>&1 || fail "dslr match"
cp $O/N/db.db $O/db_matched.db
log "dslr matched; $(dbcam $O/N/db.db)"
global_raw $O/N $O/img
[ -e $O/N/txt/best ] && score $O N $O/N/txt/best/images.txt $G/images.txt dslr || log "dslr N no model"
for arm in V K; do
  case $arm in K) cal=$O/calib.txt;; *) cal="";; esac
  arm_poses $O/$arm $O/img $O/db_matched.db "$cal"
  [ -s $O/$arm/sparse/0/images.txt ] && score $O $arm $O/$arm/sparse/0/images.txt $G/images.txt dslr || log "dslr $arm no model"
done
rm -f $O/N/db.db $O/db_matched.db
DKE=-i dk /opt/3dgrut/.venv/bin/python - <<'PY' >> $L 2>&1  # -i: without it docker drops the heredoc and python exits 0 (card 33)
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
PY
rc=$?
[ $rc -eq 0 ] && [ -s $I/c33_summary.json ] || { log "C33_SCORE_FAIL summary rc $rc"; exit 1; }
log "C33_DONE"
