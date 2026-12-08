# The recon image as a docker image, for the shared AWS L40S (same contents as rtos_recon.sif from post.sh).
# Build: docker build --build-arg JOBS=4 -t rtos-recon -f Dockerfile .   (the folder holding post.sh)
FROM nvidia/cuda:12.8.1-devel-ubuntu24.04
ARG JOBS=4
COPY post.sh /post.sh
RUN JOBS=$JOBS nice -n 19 bash /post.sh && rm /post.sh
ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 ETH3D_EVAL=/opt/eth3d/ETH3DMultiViewEvaluation
