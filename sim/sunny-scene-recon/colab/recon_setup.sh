#!/bin/bash
# One-time recon VM setup on a Colab L4: COLMAP 4.2.1 (CUDA), the ETH3D evaluator, ETH3D delivery_area, 3DGRUT
# (bb203b1-era installer minus Kaolin and tcnn, plus the no-transform export patch), an Open3D 0.19 venv, and
# Isaac Sim 6.2 pip (for the R2 render). Copied from setup.sh and the frozen grut_setup.sh, grut_setup2.sh,
# isaac_pip2.sh, tsdf_oracle.sh. About 50 min. Code is expected at /content/code (this folder).
# Usage: cd /content; setsid nohup bash /content/code/recon_setup.sh > /content/setup.log 2>&1 &   (ends SETUP_ALL_DONE)
set -x
export DEBIAN_FRONTEND=noninteractive TORCH_CUDA_ARCH_LIST="8.9" TCNN_CUDA_ARCHITECTURES=89
apt-get update -qq
apt-get install -y -qq git cmake ninja-build build-essential p7zip-full \
  libboost-program-options-dev libboost-graph-dev libboost-system-dev libboost-filesystem-dev \
  libeigen3-dev libfreeimage-dev libopenimageio-dev openimageio-tools libmetis-dev libgoogle-glog-dev \
  libgtest-dev libgmock-dev libsqlite3-dev libglew-dev libcgal-dev libceres-dev libsuitesparse-dev \
  libcurl4-openssl-dev libssl-dev libflann-dev libopencv-dev libpcl-dev ffmpeg \
  vulkan-tools libvulkan1 libglu1-mesa libxt6 libsm6 libxrender1 > /content/apt.log 2>&1
pip install -q uv

mkdir -p /content/eth3d
(cd /content/eth3d && for f in delivery_area_dslr_undistorted delivery_area_dslr_scan_eval; do
   wget -q https://www.eth3d.net/data/$f.7z && 7z x -y $f.7z > /dev/null; done; echo "DATA_DONE $?") > /content/data.log 2>&1 &

[ -x /content/o3d19/bin/python ] || { uv venv -q /content/o3d19 --python 3.12 && \
  uv pip install -q --python /content/o3d19/bin/python open3d==0.19.0 scipy pillow trimesh rtree; }
echo "O3D19_DONE $?"

# 3DGRUT (background; its CUDA builds and the COLMAP build share the CPUs)
(cd /content && rm -rf 3dgrut && git clone -q --recursive https://github.com/nv-tlabs/3dgrut.git && cd 3dgrut && \
  git log -1 --format='GRUT_COMMIT %h %cd' && \
  sed -i 's#^INSTALL_TCNN_WITH_UV=1 bash#echo skip tcnn \#&#; s#^if \[ "${CUDA_MAJOR_TARGET:-0}" -le 12 \]; then#if true; then#; s#^uv pip install -e .\[playground\]#uv pip install pygltflib#; s#^python -c "import kaolin.*##' install_env_uv.sh && \
  sed -i '/^if importlib.util.find_spec("tinycudann")/,/^    print("tiny-cuda-nn: ready")/d' install_env_uv.sh && \
  MAX_JOBS=4 bash install_env_uv.sh 3dgrut && . .venv/bin/activate && \
  MAX_JOBS=4 uv pip install --no-cache --no-build-isolation -r requirements_extra.txt && uv pip install pygltflib trimesh rtree && \
  bash scripts/install_slangc.sh && \
  python -c "import torch, threedgrut, ppisp; from fused_ssim import fused_ssim; print('GRUT_OK', torch.__version__, torch.cuda.is_available())"
 python - <<'PY'
p = "/content/3dgrut/threedgrut/export/scripts/export_usd.py"
s = open(p).read()
k = '    if args.format == "nurec":\n'
if "LOCAL_PATCH_NO_TRANSFORM" not in s:
    s = s.replace(k, k + "        if args.no_transform: conf.export_usd.apply_normalizing_transform = False  # LOCAL_PATCH_NO_TRANSFORM\n", 1)
    open(p, "w").write(s)
print("export_usd no-transform patch", "LOCAL_PATCH_NO_TRANSFORM" in open(p).read())
PY
 echo GRUT_DONE) > /content/grut_setup.log 2>&1 &

# ETH3D evaluator
cd /content && git clone -q https://github.com/ETH3D/multi-view-evaluation.git && cd multi-view-evaluation && \
  sed -i 's/-std=c++11/-std=c++17/g; s/CMAKE_CXX_STANDARD 11/CMAKE_CXX_STANDARD 17/g' CMakeLists.txt && mkdir -p build && cd build && \
  cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=17 > /content/eval_cmake.log 2>&1 && make -j4 > /content/eval_make.log 2>&1
echo "EVAL_DONE $?"

# COLMAP 4.2.1 with CUDA (PatchMatch). The linker flag fixes _glapi_tls_Current.
cd /content && git clone -q --depth 1 --branch 4.2.1 https://github.com/colmap/colmap.git && mkdir -p colmap/build && cd colmap/build && \
  cmake .. -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=89 -DGUI_ENABLED=OFF \
    -DCMAKE_EXE_LINKER_FLAGS="-Wl,--no-as-needed -lGLdispatch" > /content/cmake.log 2>&1 && \
  ninja -j8 > /content/ninja.log 2>&1 && ninja install > /dev/null 2>&1
echo "COLMAP_DONE $?"
wait
cat /content/data.log; tail -3 /content/grut_setup.log

# Isaac Sim 6.2 pip, last (large download; only R2 needs it)
export UV_SYSTEM_PYTHON=false
[ -x /content/isim/bin/python ] || { uv venv -q -p 3.12 /content/isim && \
  uv pip install -q --python /content/isim/bin/python "isaacsim[all,extscache]==6.2.0" --extra-index-url https://pypi.nvidia.com \
    --index-strategy unsafe-best-match > /content/isim_pip.log 2>&1; }
/content/isim/bin/python -c "import isaacsim, importlib.metadata as m; print('ISAAC_OK', m.version('isaacsim'))"
df -h /content | tail -1
echo SETUP_ALL_DONE
