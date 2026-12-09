#!/bin/bash
# Card 20261209-20 (predictivity, collider axis) on the shared AWS L40S, from ~/manip: 4 twins x 8 policy-task pairs,
# one aws_isaac.sh run each (lock per run). Twins in order R, C1, C2, then the R2 ceiling, so a late stop still leaves
# R against C1 complete; within a twin, collider-relevant variants first (v4, v3, v1, v2).
# A 60 s gap after each run lets other divisions' 20 s lock pollers in (P62). Resumable: done seeds are skipped.
cd ~/manip
CARD=20261209-20-predictivity-collider-axis
P=~/rtos-artifacts/twins/delivery_area/predictivity
# seal check: the box copies must match the card's sealed_sha256 and the twin files recon's manifest; abort otherwise
python3 - "$CARD" "$P" > $CARD.sealcheck.txt <<'PY' || { cat $CARD.sealcheck.txt; exit 9; }
import hashlib, json, os, sys
card, P = sys.argv[1], sys.argv[2]
sealed = json.load(open(f"{card}.card.json"))["sealed_sha256"]
twin = {"cap3m.usdz": "d68e65d594881f45dba48223b60bf441c104a6a2057432c34574a19b9e2c5871",
        "collider_R_card11.ply": "91a9b9689f8b399e32eb789786727b3fcc81f6d5b58864e783cc9058fde64fd7",
        "collider_C1_v0.ply": "0eb8bc35454db489c1856a5617f6d49f996263356cc8e850baae328c09ea4752",
        "collider_C2_v03.ply": "bb84a41dd207d1e20817a1e6cb1834a90f611b3dda384cd7d8ed884915f89203"}
want = {os.path.basename(k): v for k, v in sealed.items() if os.path.exists(os.path.basename(k))}
want.update({os.path.join(P, k): v for k, v in twin.items()})
need = {"isaac_t1.py", "load_twin.py", "predicates.py", "aws_isaac.sh", "predictivity_run.sh", "pick_place_cube.json", "pick_place_cube_far.json"}
bad = sorted(need - set(want)) + [f for f, v in want.items() if hashlib.sha256(open(f, "rb").read()).hexdigest() != v]
print("sealed ok" if not bad else f"MISMATCH {bad}", sorted(want))
sys.exit(1 if bad else 0)
PY
declare -A COL=([R]=collider_R_card11.ply [R2]=collider_R_card11.ply [C1]=collider_C1_v0.ply [C2]=collider_C2_v03.ply)
declare -A SEEDS=([R]=0-39 [R2]=40-79 [C1]=0-39 [C2]=0-39)
# v1 to v3 pass the pose load_twin.place returns on v0.3 for both footprints (-2.608, 1.241, 180 deg; its grid search
# takes minutes of CPU per Isaac start), so the placement is the same and computed once
M="--place=-2.608,1.241,180"  # "=" so argparse does not read the negative value as an option
declare -A VAR=([v1]="$M" [v2]="$M --task pick_place_cube_far.json" [v3]="$M --layout floor" [v4]="--layout floor --place 4.8,-1.75,210")
declare -A POL=([stock]="" [yaw]="--yaw-grasp")
for tw in R C1 C2 R2; do for v in v4 v3 v1 v2; do for p in yaw stock; do
  RUN=$CARD-$tw-$p-$v
  [ "$(ls $RUN/trials 2>/dev/null | wc -l)" -ge 40 ] && continue
  bash aws_isaac.sh $RUN ${SEEDS[$tw]} --twin twins/delivery_area/v0.3 --appearance $P/cap3m.usdz --collider $P/${COL[$tw]} \
    ${POL[$p]} ${VAR[$v]}
  rc=$?
  echo "$(date -u +%FT%TZ) $RUN exit $rc trials $(ls $RUN/trials 2>/dev/null | wc -l)" >> $CARD.log
  sleep 60
done; done; done
echo "$(date -u +%FT%TZ) all done" >> $CARD.log
