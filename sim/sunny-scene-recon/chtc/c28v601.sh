#!/bin/bash
# card 28 dev note: the chosen Isaac setting (Linear tone map, sRGB on) rendered with manip's Isaac Sim 6.0.1 pip venv
# (read only, nothing installed: PYTHONNOUSERSITE=1), then scored like card 28's held-out set. ~/LOCK per step, 20 s.
cd ~/recon/run; I=c28; O=$I/v601; L=$I/v601.log; mkdir -p $O $I/v601code; cp code/isaac_heldout.py $I/v601code/; cp isaac_c28.py.up $I/v601code/isaac_c28.py
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon c28-v601 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs c28-v601 ~/LOCK/owner && unlock' EXIT
lock isaac
env PYTHONNOUSERSITE=1 OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y timeout 1800 $HOME/manip/venv/bin/python $I/v601code/isaac_c28.py \
  usdz/cap3m.usdz r5_ppisp_off/cap3m_ppisp/on/views.json $O $I/chosen.json > $O/isaac.log 2>&1; echo "$(date -u) isaac rc $?" >> $L; unlock
lock score
docker run --rm --gpus all --shm-size=16g --user $(id -u):$(id -g) -v ~/recon/run:/scratch -w /scratch rtos-recon bash -c \
  "cd /scratch/3dgrut && . /opt/3dgrut/.venv/bin/activate && export HOME=/scratch PYTHONPATH=/scratch/3dgrut:/scratch/pyextra_r5 && \
   PNG_FROM=/scratch/$O:linear_srgb python /scratch/code/grut_heldout.py /scratch/r5_cap3m/ckpt_last.pt /scratch/$O/score" > $O/score.log 2>&1
unlock; grep "^mean" $O/score.log >> $L; echo "V601_DONE $(date -u)" >> $L
