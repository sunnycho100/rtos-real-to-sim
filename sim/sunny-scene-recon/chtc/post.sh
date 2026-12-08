#!/bin/bash
# Image contents for the RTOS recon container (CHTC sm_89 GPUs: L40S, L40), run as fake root inside a writable
# sandbox of nvidia/cuda:12.8.1-devel-ubuntu24.04 by build.sh: COLMAP 4.2.1 with CUDA, the ETH3D evaluator, 3DGRUT
# bb203b1 (installer minus Kaolin and tcnn, plus the no-transform export patch, as the frozen grut_setup.sh and
# grut_setup2.sh did on Colab), and an Open3D 0.19 venv. Jobs set UV_PYTHON_INSTALL_DIR=/opt/uv-python.
set -ex
echo 'APT::Sandbox::User "root";' > /etc/apt/apt.conf.d/99sandbox  # fake root cannot drop to _apt
export DEBIAN_FRONTEND=noninteractive TORCH_CUDA_ARCH_LIST=8.9 JOBS=${JOBS:-12}; export MAX_JOBS=$JOBS  # JOBS=4 on the shared AWS box
export UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_CACHE_DIR=/tmp/uvcache
apt-get update -qq
apt-get install -y -qq git cmake ninja-build build-essential p7zip-full wget curl ca-certificates python3 \
  libboost-program-options-dev libboost-graph-dev libboost-system-dev libboost-filesystem-dev \
  libeigen3-dev libfreeimage-dev libopenimageio-dev openimageio-tools libmetis-dev libgoogle-glog-dev \
  libgtest-dev libgmock-dev libsqlite3-dev libglew-dev libcgal-dev libceres-dev libsuitesparse-dev \
  libcurl4-openssl-dev libssl-dev libflann-dev libopencv-dev libpcl-dev ffmpeg libgl1 libegl1 libgomp1
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

mkdir -p /opt/src /opt/eth3d && cd /opt/src
git clone -q https://github.com/ETH3D/multi-view-evaluation.git && cd multi-view-evaluation
sed -i 's/-std=c++11/-std=c++17/g; s/CMAKE_CXX_STANDARD 11/CMAKE_CXX_STANDARD 17/g' CMakeLists.txt
mkdir -p build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=17 && make -j$JOBS
cp ETH3DMultiViewEvaluation /opt/eth3d/

cd /opt/src && git clone -q --depth 1 --branch 4.2.1 https://github.com/colmap/colmap.git && mkdir -p colmap/build && cd colmap/build
cmake .. -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=89 -DGUI_ENABLED=OFF \
  -DCMAKE_EXE_LINKER_FLAGS="-Wl,--no-as-needed -lGLdispatch"
ninja -j$JOBS && ninja install
colmap -h | head -3

uv venv -q /opt/o3d19 --python 3.12
uv pip install -q --python /opt/o3d19/bin/python open3d==0.19.0 scipy pillow trimesh rtree plyfile matplotlib

cd /opt && git clone -q --recursive https://github.com/nv-tlabs/3dgrut.git && cd 3dgrut
git checkout -q bb203b1 && git submodule update --init --recursive -q
sed -i 's#^INSTALL_TCNN_WITH_UV=1 bash#echo skip tcnn \#&#; s#^if \[ "${CUDA_MAJOR_TARGET:-0}" -le 12 \]; then#if true; then#; s#^uv pip install -e .\[playground\]#uv pip install pygltflib#; s#^python -c "import kaolin.*##' install_env_uv.sh
sed -i '/^if importlib.util.find_spec("tinycudann")/,/^    print("tiny-cuda-nn: ready")/d' install_env_uv.sh
bash install_env_uv.sh 3dgrut || echo "installer stopped early (Kaolin step on Colab); finishing steps 8 and 9 by hand"
. .venv/bin/activate
uv pip install --no-build-isolation -r requirements_extra.txt
uv pip install pygltflib trimesh rtree
bash scripts/install_slangc.sh
python - <<'PY'
p = "/opt/3dgrut/threedgrut/export/scripts/export_usd.py"
s = open(p).read()
k = '    if args.format == "nurec":\n'
if "LOCAL_PATCH_NO_TRANSFORM" not in s:
    s = s.replace(k, k + "        if args.no_transform: conf.export_usd.apply_normalizing_transform = False  # LOCAL_PATCH_NO_TRANSFORM\n", 1)
    open(p, "w").write(s)
assert "LOCAL_PATCH_NO_TRANSFORM" in open(p).read()
PY
python -c "import torch, threedgrut, ppisp, pxr; from fused_ssim import fused_ssim; print('GRUT_OK', torch.__version__)"
deactivate
chmod -R a+rX /opt
rm -rf /opt/src /tmp/uvcache /var/lib/apt/lists/*