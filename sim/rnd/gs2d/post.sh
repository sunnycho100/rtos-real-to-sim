#!/bin/bash
# rnd image recipe, run as fake root inside a writable sandbox of nvidia/cuda:12.8.1-devel-ubuntu24.04 by build.sh
# (CHTC build nodes fail a def file's %post; recon's sandbox pattern, lesson P46). gsplat 512d366 with the 2DGS backward
# patch, MoGe-2, Open3D 0.19, torchmetrics in /opt/gs; the ETH3D evaluator in /opt/eth3d. Kernels for sm_80 (+PTX, so
# sm_86 and sm_90 load it), sm_89, sm_120. Jobs set PATH=/opt/gs/bin, ETH3D_EVAL and GSPLAT_EXAMPLES themselves.
set -ex
echo 'APT::Sandbox::User "root";' > /etc/apt/apt.conf.d/99sandbox
export DEBIAN_FRONTEND=noninteractive TORCH_CUDA_ARCH_LIST="8.0+PTX;8.9;12.0" MAX_JOBS=16
export UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_CACHE_DIR=/tmp/uvcache
apt-get update -qq
apt-get install -y -qq git cmake ninja-build build-essential p7zip-full wget curl ca-certificates \
  libeigen3-dev libboost-filesystem-dev libpcl-dev libgl1 libegl1 libgomp1 libglib2.0-0
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

mkdir -p /opt/src /opt/eth3d && cd /opt/src
git clone -q https://github.com/ETH3D/multi-view-evaluation.git && cd multi-view-evaluation
sed -i 's/-std=c++11/-std=c++17/g; s/CMAKE_CXX_STANDARD 11/CMAKE_CXX_STANDARD 17/g' CMakeLists.txt
mkdir -p build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=17 && make -j16
cp ETH3DMultiViewEvaluation /opt/eth3d/

uv venv -q /opt/gs --python 3.12
. /opt/gs/bin/activate
uv pip install -q torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
cd /opt && git clone -q https://github.com/nerfstudio-project/gsplat.git && cd gsplat
git checkout -q 512d366b67073d77ca099ede742683c165dfc23b && git submodule update --init --recursive --depth 1
uv pip install -q "pycolmap>=3.10.0" \
  viser "git+https://github.com/nerfstudio-project/nerfview@4538024fe0d15fd1a0e4d760f3695fc44ca72787" \
  "imageio[ffmpeg]" "numpy>=2,<3" scipy scikit-learn tqdm torchmetrics==1.8.2 opencv-python-headless \
  "tyro>=0.8.8,!=1.0.9,!=1.0.10" Pillow piexif tensorboard tensorly pyyaml matplotlib splines open3d==0.19.0 \
  ninja setuptools wheel huggingface_hub safetensors
uv pip install -q --no-build-isolation -e /opt/gsplat
uv pip install -q --no-deps "git+https://github.com/microsoft/MoGe.git" "git+https://github.com/EasternJournalist/utils3d.git"
python - <<'PY'
# gsplat 512d366 2DGS backward: "grad.depths must be contiguous" on torch 2.9 (same fix as the frozen gs2d_patch.py)
from pathlib import Path
p = Path("/opt/gsplat/gsplat/cuda/_wrapper.py")
s = p.read_text()
fix = "        v_means2d, v_depths, v_ray_transforms, v_normals = (t.contiguous() for t in (v_means2d, v_depths, v_ray_transforms, v_normals))\n"
a = "    def backward(cls, ctx, v_radii, v_means2d, v_depths, v_ray_transforms, v_normals):\n"
b = "        v_batch_ids,\n        v_camera_ids,\n        v_gaussian_ids,\n        v_indptr,\n        v_radii,\n        v_means2d,\n        v_depths,\n        v_ray_transforms,\n        v_normals,\n    ):\n"
if fix not in s:
    assert s.count(a) == 1 and s.count(b) == 1
    s = s.replace(a, a + fix).replace(b, b + fix)
    p.write_text(s)
print("PATCHED", s.count(fix))
PY
python -c "import gsplat, open3d, torchmetrics, moge; from gsplat.rendering import rasterization_2dgs; from moge.model.v2 import MoGeModel; print('RND_GS_OK', gsplat.__version__, open3d.__version__)"
deactivate
chmod -R a+rX /opt
rm -rf /opt/src /tmp/uvcache /var/lib/apt/lists/*