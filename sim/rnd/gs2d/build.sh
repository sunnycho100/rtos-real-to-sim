#!/bin/bash
# CHTC batch build of rnd_gs.sif (recon's sandbox pattern): sandbox from the CUDA devel image, post.sh as fake root, pack.
# Usage: condor_submit build.sub   (from ~/rtos-rnd on CHTC). Image goes to /staging/s/$USER/rtos/rnd_gs.sif.
set -x
export HOME=$_CONDOR_SCRATCH_DIR APPTAINER_TMPDIR=$_CONDOR_SCRATCH_DIR/atmp APPTAINER_CACHEDIR=$_CONDOR_SCRATCH_DIR/acache
unset SINGULARITY_CACHEDIR SINGULARITY_TMPDIR
mkdir -p $APPTAINER_TMPDIR $APPTAINER_CACHEDIR stmp && chmod 1777 stmp
apptainer build --sandbox sb docker://nvidia/cuda:12.8.1-devel-ubuntu24.04 > build.log 2>&1 || { tail build.log; exit 1; }
cp post.sh sb/post.sh
apptainer exec --fakeroot --writable --bind $PWD/stmp:/tmp sb bash /post.sh >> build.log 2>&1; rc=$?
grep -n "RND_GS_OK\|PATCHED" build.log; tail -20 build.log
[ $rc -eq 0 ] || exit $rc
rm -f sb/post.sh
apptainer build rnd_gs.sif sb >> build.log 2>&1 || { tail build.log; exit 1; }
rm -rf sb
# $USER is empty inside HTCondor jobs (a 3 h build lost its image to /staging/s//rtos); take the login name from id.
U=$(id -un); ST=/staging/s/$U/rtos
mkdir -p out
if mkdir -p $ST && mv rnd_gs.sif $ST/rnd_gs.sif; then ls -la $ST/rnd_gs.sif; else mv rnd_gs.sif out/; echo "staging failed, image returned in out/"; fi
