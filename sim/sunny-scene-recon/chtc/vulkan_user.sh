#!/bin/bash
# Copied from sim/manip/chtc/vulkan_user.sh (itself from the ecm project on CHTC), unchanged.
# Without root: give the job's container the user-space Vulkan and GL driver that matches the host's kernel driver,
# extracted from NVIDIA's .run into scratch, and point the Vulkan loader at it. Source it: `. vulkan_user.sh`.
# Exports LD_LIBRARY_PATH, VK_ICD_FILENAMES and VK_DRIVER_FILES; NVRUN_DIR holds the libraries.
ver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader 2> /dev/null | head -1)
# containers without nvidia-smi: the kernel module reports the same version
[ -n "$ver" ] || ver=$(grep -oE '[0-9]{3}\.[0-9]+(\.[0-9]+)?' /proc/driver/nvidia/version | head -1)
NVRUN_DIR=${NVRUN_DIR:-$PWD/nvrun-$ver}
if [ ! -s "$NVRUN_DIR/libGLX_nvidia.so.$ver" ]; then
  python - "$ver" <<'EOF'
import sys, urllib.request
ver = sys.argv[1]
for url in (f"https://us.download.nvidia.com/tesla/{ver}/NVIDIA-Linux-x86_64-{ver}.run",
            f"https://download.nvidia.com/XFree86/Linux-x86_64/{ver}/NVIDIA-Linux-x86_64-{ver}.run"):
    try:
        urllib.request.urlretrieve(url, f"NVIDIA-{ver}.run"); print("[vulkan_user] got", url); break
    except Exception as e:
        print("[vulkan_user] miss", url, e)
EOF
  sh "NVIDIA-$ver.run" --extract-only --target "$NVRUN_DIR" > /dev/null && rm -f "NVIDIA-$ver.run"
fi
cd "$NVRUN_DIR" && for f in lib*.so.$ver; do ln -sf "$f" "${f%.$ver}.0" 2>/dev/null; ln -sf "$f" "${f%.$ver}.1" 2>/dev/null; ln -sf "$f" "${f%.$ver}" 2>/dev/null; done; cd - > /dev/null
printf '{"file_format_version":"1.0.1","ICD":{"library_path":"%s/libGLX_nvidia.so.0","api_version":"1.4.303"}}\n' "$NVRUN_DIR" > "$NVRUN_DIR/nvidia_icd.json"
export LD_LIBRARY_PATH=$NVRUN_DIR:${LD_LIBRARY_PATH:-}
export VK_ICD_FILENAMES=$NVRUN_DIR/nvidia_icd.json VK_DRIVER_FILES=$NVRUN_DIR/nvidia_icd.json
echo "[vulkan_user] driver $ver, libraries in $NVRUN_DIR"
