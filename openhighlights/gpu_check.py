"""Standalone GPU/ROCm/CUDA verification smoke test.

Ported from clipmaker/clipmaker/gpu_check.py (plan.md §10) -- same pattern,
same two GPUs on this machine (AMD RX 9060 XT / ROCm, NVIDIA RTX 5060 Ti /
CUDA). Used by scripts/setup_rocm.sh and scripts/setup_cuda.sh to verify
the GPU is actually usable by torch after setup, not just "present".

Usage: python -m openhighlights.gpu_check
"""
from __future__ import annotations

import time


def main() -> None:
    import torch

    print(f"torch version:      {torch.__version__}")
    print(f"torch.version.cuda:  {getattr(torch.version, 'cuda', None)}")
    print(f"torch.version.hip:   {getattr(torch.version, 'hip', None)}")
    available = torch.cuda.is_available()
    print(f"cuda/hip available:  {available}")

    if not available:
        print(
            "\nNo GPU detected by torch. If you expected ROCm/CUDA acceleration, "
            "verify `rocminfo`/`nvidia-smi` sees the card and that you installed "
            "a matching GPU-built torch wheel (not the default CPU-only one)."
        )
        return

    name = torch.cuda.get_device_name(0)
    print(f"device name:         {name}")

    size = 4096
    a = torch.randn(size, size)
    b = torch.randn(size, size)

    start = time.perf_counter()
    _ = a @ b
    cpu_s = time.perf_counter() - start

    a_gpu = a.to("cuda")
    b_gpu = b.to("cuda")
    _ = a_gpu @ b_gpu  # warm-up: first matmul pays one-time kernel JIT/load cost
    torch.cuda.synchronize()
    start = time.perf_counter()
    _ = a_gpu @ b_gpu
    torch.cuda.synchronize()
    gpu_s = time.perf_counter() - start

    print(f"\n{size}x{size} matmul timing:")
    print(f"  CPU: {cpu_s * 1000:.1f} ms")
    print(f"  GPU: {gpu_s * 1000:.1f} ms")
    if gpu_s < cpu_s:
        print("GPU path is active and faster than CPU, as expected.")
    else:
        print(
            "WARNING: GPU was not faster than CPU for this test -- double "
            "check the GPU is actually being used and isn't thermal/power "
            "throttled or contended by another process."
        )


if __name__ == "__main__":
    main()
