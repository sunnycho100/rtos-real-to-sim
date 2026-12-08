#!/bin/bash
# On the submit node: start the interactive build job detached from this login.
cd ~/rtos-rnd && rm -f /staging/s/$USER/rtos/rnd_build_log.txt
setsid nohup condor_submit -i build.sub < build_cmds.txt > build_session.log 2>&1 &
echo "[start_build] started"
