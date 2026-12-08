#!/bin/bash
# CHTC build job: a writable sandbox of the CUDA devel image, post.sh run in it as fake root (a def file's %post
# fails on CHTC build nodes with "no such file or directory"), then the sandbox packed as a .sif, returned to the submit directory.
# Usage: condor_submit build.sub   (from ~/rtos-recon on CHTC)
set -x
export HOME=$_CONDOR_SCRATCH_DIR APPTAINER_TMPDIR=$_CONDOR_SCRATCH_DIR/atmp APPTAINER_CACHEDIR=$_CONDOR_SCRATCH_DIR/acache
unset SINGULARITY_CACHEDIR SINGULARITY_TMPDIR
mkdir -p $APPTAINER_TMPDIR $APPTAINER_CACHEDIR stmp && chmod 1777 stmp
apptainer build --sandbox sb docker://nvidia/cuda:12.8.1-devel-ubuntu24.04 > build.log 2>&1 || { tail build.log; exit 1; }
cp post.sh sb/post.sh
apptainer exec --fakeroot --writable --bind $PWD/stmp:/tmp sb bash /post.sh >> build.log 2>&1; rc=$?
tail -30 build.log
[ $rc -eq 0 ] || exit $rc
rm -f sb/post.sh
apptainer build rtos_recon.sif sb >> build.log 2>&1 || { tail build.log; exit 1; }
rm -rf sb; ls -la rtos_recon.sif  # returned to ~/rtos-recon: staging is near its 100 GB quota
