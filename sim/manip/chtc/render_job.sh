#!/bin/bash
# Render a minilab card's saved states on a CHTC CPU node (OSMesa), for cards run on the Mac mini (no window server).
# usage: render_job.sh <card id>
# Inputs: code_render.tar.gz (sim/manip, sim/vla_sim.py, sim/menagerie/franka_emika_panda, sim/minilab, harness/contact_sheet.py, menagerie panda, ur10e and robotiq_2f85_v4) and
#         states_<card id>.tar.gz (experiments/minilab/<card id>/ with trials.jsonl and cond/*/states/*.npz).
# Output: rendered_<card id>.tar.gz with experiments/minilab/<card id>/ (sheets, trials.jsonl with sha256s) and
#         art/evidence/<card id>/ (videos, to be placed under $RTOS_ARTIFACTS/evidence/).
set -u
ID=$1
export HOME=$PWD MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa RTOS_ARTIFACTS=$PWD/art
tar -xzf code_render.tar.gz && tar -xzf states_$ID.tar.gz && rm code_render.tar.gz states_$ID.tar.gz
# the image ships cpython 3.11 in read-only /opt/uv-python, so nothing is downloaded or written there
uv venv -q --python 3.11 venv && VIRTUAL_ENV=$PWD/venv uv pip install -q mujoco==3.14.0 numpy pillow python-dotenv opencv-python-headless || exit 20
# lift cards (UR10e, UR20 stand-in, Robotiq) replay through minilab's lift renderer
case $ID in *ur10e*|*ur20*|*robotiq*) R=render_lift_states.py ;; *) R=render_from_states.py ;; esac
venv/bin/python sim/minilab/$R experiments/minilab/$ID > render.log 2>&1
rc=$?; tail -15 render.log
cp render.log experiments/minilab/$ID/render.log
tar czf rendered_$ID.tar.gz experiments/minilab/$ID art/evidence/$ID 2>/dev/null || tar czf rendered_$ID.tar.gz experiments/minilab/$ID
exit $rc
