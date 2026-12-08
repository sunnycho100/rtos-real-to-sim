#!/bin/bash
# From the fleet worktree on the Mac: ship the code to ~/rtos-fleet on CHTC and submit.
#   [SUBVARS="vturn=0.3 wmax=0.5"] bash sim/fleet/chtc/submit.sh <card id> <scenario name> "<seed ranges, e.g. 0-4 5-9>" [run_fleet args...]
# SUBVARS: extra condor_submit variables (fleet.sub turns vturn and wmax into FLEET_VTURN and FLEET_WMAX)
set -eu
ID=$1; SCEN=$2; RANGES=$3; shift 3
C=$(git rev-parse --short HEAD)
# one frozen code tarball per card: a later submit must not change the code under jobs still queued
tar czf /tmp/fleet_code_$ID.tgz sim/fleet/*.py sim/fleet/scenarios sim/sunny-isaac-sim/demos/fleet.py sim/manip/load_twin.py
ssh chtc 'mkdir -p ~/rtos-fleet/logs ~/rtos-fleet/results && cp -n ~/rtos-manip/vulkan_user.sh ~/rtos-fleet/'
scp -q /tmp/fleet_code_$ID.tgz sim/fleet/chtc/fleet_job.sh sim/fleet/chtc/fleet.sub chtc:rtos-fleet/
ssh chtc "cd ~/rtos-fleet && chmod +x fleet_job.sh && condor_submit fleet.sub id=$ID scen=$SCEN commit=$C ${SUBVARS:-} 'extra=$*' -queue 'seeds in ($RANGES)'"
