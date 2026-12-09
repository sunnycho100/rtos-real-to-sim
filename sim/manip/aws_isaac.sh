#!/bin/bash
# On the shared AWS L40S: run isaac_t1.py in ~/manip/venv (Isaac Sim 6.0.1, pip) under the shared GPU lock ~/LOCK.
# usage (on the box, from ~/manip): nohup bash aws_isaac.sh <run_id> <seeds a-b> [isaac_t1.py options] &   results in ~/manip/<run_id>
# Waits for the lock (mkdir, polled every 20 s), holds it only for the run, and releases it on exit.
# Skips seeds already done (isaac_t1.py). Never touches the box's shutdown timer (P53).
# PYTHONUSERBASE stays private to manip, so nothing reads or writes the shared ~/.local (P49).
set -u
RUN=$1; SEEDS=$2; shift 2
cd ~/manip
until mkdir ~/LOCK 2>/dev/null; do sleep 20; done
echo "manip $RUN" > ~/LOCK/owner
trap 'rm -f ~/LOCK/owner; rmdir ~/LOCK' EXIT
export PYTHONUSERBASE=$HOME/manip/userbase OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
TYPE=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-type)
mkdir -p $RUN
echo "$TYPE" > $RUN/instance_type.txt
echo "$(date -u +%FT%TZ) start on aws $TYPE, $(ls $RUN/trials 2>/dev/null | wc -l) seeds already done" >> $RUN/attempts.log
venv/bin/python gpumem.py $RUN &
VR=$!
venv/bin/python isaac_t1.py $RUN --seeds $SEEDS --cameras delivery_area.json --predicates . "$@" > $RUN/isaac.log 2>&1
rc=$?; kill $VR 2>/dev/null
[ -s $RUN/metrics.json ] || rc=3
echo "$(date -u +%FT%TZ) exit $rc" >> $RUN/attempts.log
exit $rc
