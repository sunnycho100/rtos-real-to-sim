#!/bin/bash
# On the shared AWS L40S (Isaac Sim workstation AMI, ~/IsaacSim 6.1): Isaac Lab v3.0.0 linked to that Isaac Sim, plus skrl.
# CPU only, no GPU lock needed. Usage: bash setup_lab.sh > ~/rnd/setup_lab.log 2>&1 (ends LAB_READY)
set -x
export PYTHONUSERBASE=~/rnd/userbase  # never install into the shared ~/.local (lesson P49)
mkdir -p ~/rnd && cd ~/rnd
[ -d IsaacLab ] || git clone -q --depth 1 --branch v3.0.0 https://github.com/isaac-sim/IsaacLab
cd IsaacLab && ln -sfn ~/IsaacSim _isaac_sim
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
./isaaclab.sh --install skrl > ~/rnd/lab_install.log 2>&1; echo "install rc $?"; tail -5 ~/rnd/lab_install.log
./isaaclab.sh -p -c "import isaaclab, skrl; print('LAB_IMPORT_OK', skrl.__version__)" 2>&1 | tail -2
ls source/isaaclab_tasks/isaaclab_tasks/direct/ | grep -i shadow
grep -rn "Shadow-Hand.*Over\|Shadow-Handover" source/isaaclab_tasks/isaaclab_tasks/direct/*/__init__.py | head
echo LAB_READY
