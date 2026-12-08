#!/bin/bash
# On the submit node: start the interactive build job detached from this login. Progress: /staging/s/$USER/rtos/manip_build_log.txt
cd ~/rtos-manip && mkdir -p logs /staging/s/$USER/rtos && rm -f /staging/s/$USER/rtos/manip_build_log.txt
setsid nohup condor_submit -i build.sub < build_cmds.txt > logs/build_session.log 2>&1 &
echo "[start_build] started"
