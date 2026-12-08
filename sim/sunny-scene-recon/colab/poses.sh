#!/bin/bash
# One pose solve per capture (11-26 plan Task 1): writes CAPTURE/sparse/0/{cameras,images,points3D}.txt, the
# undistorted PINHOLE model every later stage reads, and CAPTURE/poses.json {source, n_images, n_registered}.
#   bash poses.sh CAPTURE                    solve: SIFT, exhaustive matching, global_mapper, orientation aligner
#   bash poses.sh CAPTURE GIVEN_MODEL_DIR    given poses (a COLMAP TXT model, e.g. ETH3D dslr_calibration_undistorted)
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
  $COLMAP feature_extractor --database_path $S/db.db --image_path $CAP/images --ImageReader.camera_model PINHOLE --ImageReader.single_camera 1
  $COLMAP exhaustive_matcher --database_path $S/db.db
  $COLMAP global_mapper --database_path $S/db.db --image_path $CAP/images --output_path $S/sparse
  $COLMAP model_orientation_aligner --input_path $S/sparse/0 --output_path $S/aligned --image_path $CAP/images
  $COLMAP image_undistorter --image_path $CAP/images --input_path $S/aligned --output_path $S/undist --output_type COLMAP
  mv $CAP/images $CAP/images_raw && mv $S/undist/images $CAP/images
  $COLMAP model_converter --input_path $S/undist/sparse --output_path $CAP/sparse/0 --output_type TXT
  SRC=global_mapper
fi
R=$(grep -v '^#' $CAP/sparse/0/images.txt | awk 'NR % 2 == 1 && NF >= 10' | wc -l | tr -d ' ')  # image lines alternate with POINTS2D lines
printf '{"source": "%s", "n_images": %d, "n_registered": %d}\n' $SRC $N $R | tee $CAP/poses.json
[ $(( R * 10 )) -ge $(( N * 9 )) ] || { echo "only $R of $N images registered"; exit 1; }
