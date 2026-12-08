#!/bin/bash
# Submit isaac.sub with the shared bad-node list (harness/chtc_bad_nodes.txt, copied next to this script) excluded.
# usage (from ~/rtos-manip on CHTC): bash submit_isaac.sh [isaac_vla.sub] run=<card id> seeds=0-19 [extra=--yaw-grasp]
BAD=$(grep -oE '^[a-z0-9.-]+\.wisc\.edu' chtc_bad_nodes.txt | sed 's/.*/\&\& (TARGET.Machine =!= "&")/' | tr '\n' ' ')
SUB=isaac.sub; case "${1:-}" in *.sub) SUB=$1; shift;; esac
condor_submit $SUB "BAD=$BAD" "$@"
