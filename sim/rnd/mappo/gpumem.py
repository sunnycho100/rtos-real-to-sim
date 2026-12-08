"""GPU name and memory through NVML with ctypes, for containers without nvidia-smi.

  python gpumem.py RUN_DIR      writes RUN_DIR/gpu.txt once, then appends 'ts,used_mib' to RUN_DIR/vram_total.csv and
                                'ts,pid,used_mib' to RUN_DIR/vram_apps.csv every second until killed
"""
import ctypes
import os
import sys
import time


class Mem(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


class Proc(ctypes.Structure):
    _fields_ = [("pid", ctypes.c_uint), ("used", ctypes.c_ulonglong), ("gi", ctypes.c_uint), ("ci", ctypes.c_uint)]


def main(run):
    nv = ctypes.CDLL("libnvidia-ml.so.1")
    assert nv.nvmlInit_v2() == 0, "nvmlInit failed"
    h = ctypes.c_void_p()
    nv.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h))
    name, drv, mem = ctypes.create_string_buffer(96), ctypes.create_string_buffer(80), Mem()
    nv.nvmlDeviceGetName(h, name, 96)
    nv.nvmlSystemGetDriverVersion(drv, 80)
    nv.nvmlDeviceGetMemoryInfo(h, ctypes.byref(mem))
    with open(os.path.join(run, "gpu.txt"), "w") as f:
        f.write(f"{name.value.decode()}, {mem.total >> 20} MiB, {drv.value.decode()}\n")
    procs = getattr(nv, "nvmlDeviceGetComputeRunningProcesses_v3", None) or nv.nvmlDeviceGetComputeRunningProcesses
    while True:
        ts = int(time.time())
        nv.nvmlDeviceGetMemoryInfo(h, ctypes.byref(mem))
        with open(os.path.join(run, "vram_total.csv"), "a") as f:
            f.write(f"{ts},{mem.used >> 20}\n")
        n, arr = ctypes.c_uint(32), (Proc * 32)()
        if procs(h, ctypes.byref(n), arr) == 0:  # inside a container the list can be empty
            with open(os.path.join(run, "vram_apps.csv"), "a") as f:
                f.writelines(f"{ts},{arr[i].pid},{arr[i].used >> 20}\n" for i in range(n.value))
        time.sleep(1)


if __name__ == "__main__":
    main(sys.argv[1])
