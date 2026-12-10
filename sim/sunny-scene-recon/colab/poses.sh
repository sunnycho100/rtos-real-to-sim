#!/bin/bash
# One pose solve per capture (11-26 plan Task 1): writes CAPTURE/sparse/0/{cameras,images,points3D}.txt, the
# undistorted PINHOLE model every later stage reads, and CAPTURE/poses.json {source, n_images, n_registered}.
#   bash poses.sh CAPTURE                    solve: SIFT, exhaustive matching, global_mapper, orientation aligner
#   bash poses.sh CAPTURE GIVEN_MODEL_DIR    given poses (a COLMAP TXT model, e.g. ETH3D dslr_calibration_undistorted)
# Focal prior (card 33): CALIB=cameras.txt (one PINHOLE camera from a lens calibration) is written into the database
# and held fixed. A solve without CALIB exits 2: view_graph_calibrator gave no valid walked solve on 3 scenes (card 33).
# A database matched earlier is reused when CAPTURE/sfm/matched exists. NT caps the mapper's threads.
# Images are CAPTURE/images (subfolders allowed). Exits 1 if fewer than 90% of the images are registered.
set -eu
CAP=$1; GIVEN=${2:-}
COLMAP=${COLMAP:-colmap}
N=$(find $CAP/images -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) | wc -l | tr -d ' ')
mkdir -p $CAP/sparse/0
if [ -n "$GIVEN" ]; then
  cp $GIVEN/cameras.txt $GIVEN/images.txt $CAP/sparse/0/
  [ -f $GIVEN/points3D.txt ] && cp $GIVEN/points3D.txt $CAP/sparse/0/ || : > $CAP/sparse/0/points3D.txt
  SRC=given
else
  # compare_splat.sh lines 31 to 37, then an undistorted pair so images/ and sparse/0 match
  S=$CAP/sfm; mkdir -p $S/sparse $S/aligned
  if [ ! -f $S/matched ]; then
    $COLMAP feature_extractor --database_path $S/db.db --image_path $CAP/images --ImageReader.camera_model PINHOLE --ImageReader.single_camera 1
    $COLMAP exhaustive_matcher --database_path $S/db.db
    touch $S/matched
  fi
  if [ -n "${CALIB:-}" ]; then  # a frame from phone video has no EXIF: COLMAP would start at 1.2 x width (card 32)
    ${PY:-python3} $(dirname $0)/set_camera.py $S/db.db $CALIB
    FIX="--GlobalMapper.ba_refine_focal_length 0 --GlobalMapper.ba_refine_principal_point 0 --GlobalMapper.ba_refine_extra_params 0"
  else
    echo "CALIB missing: a solve needs the lens calibration (card 33: self-calibrated walked solves were invalid on 3 of 3 scenes)"; exit 2
  fi
  $COLMAP global_mapper --database_path $S/db.db --image_path $CAP/images --output_path $S/sparse $FIX ${NT:+--GlobalMapper.num_threads $NT}
  $COLMAP model_orientation_aligner --input_path $S/sparse/0 --output_path $S/aligned --image_path $CAP/images
  $COLMAP image_undistorter --image_path $CAP/images --input_path $S/aligned --output_path $S/undist --output_type COLMAP
  mv $CAP/images $CAP/images_raw && mv $S/undist/images $CAP/images
  $COLMAP model_converter --input_path $S/undist/sparse --output_path $CAP/sparse/0 --output_type TXT
  SRC=global_mapper${CALIB:+_calib}
fi
R=$(grep -v '^#' $CAP/sparse/0/images.txt | awk 'NR % 2 == 1 && NF >= 10' | wc -l | tr -d ' ')  # image lines alternate with POINTS2D lines
printf '{"source": "%s", "n_images": %d, "n_registered": %d}\n' $SRC $N $R | tee $CAP/poses.json
[ $(( R * 10 )) -ge $(( N * 9 )) ] || { echo "only $R of $N images registered"; exit 1; }
