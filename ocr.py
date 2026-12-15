"""EasyOCR wrapper for region text extraction (spec.md §6, plan.md §1).

Ported from clipmaker/clipmaker/ocr.py -- that project's OCR-only keyword
matching (no template images) is already proven on this exact game, so
this is a direct reuse rather than a redesign. CPU is a fine fallback
(plan.md §1); only add GPU setup if live 5 FPS sampling proves too slow.
"""
from __future__ import annotations

import sys

import cv2
import numpy as np

_GPU_SETUP_HELP = (
    "GPU requested but not available. Check:\n"
    "  - NVIDIA: `nvidia-smi` reports the card and isn't erroring\n"
    "  - AMD: `rocminfo` / `rocm-smi` report the card and aren't erroring\n"
    "  - a GPU-enabled torch wheel matching your vendor is installed, not a\n"
    "    CPU-only or other-vendor one -- see scripts/setup_cuda.sh (NVIDIA) or\n"
    "    scripts/setup_rocm.sh (AMD)\n"
    "  - re-installing easyocr afterwards didn't silently replace the GPU\n"
    "    torch/torchvision wheels with CPU-only ones\n"
    "See plan.md §10 for the full install sequence."
)


def resolve_device(device: str) -> bool:
    """Returns True if EasyOCR should run on GPU, False for CPU.

    device: "auto" | "gpu" | "cpu"
    """
    if device == "cpu":
        return False

    try:
        import torch

        available = torch.cuda.is_available()
    except ImportError:
        available = False

    if device == "gpu":
        if not available:
            raise RuntimeError(_GPU_SETUP_HELP)
        return True

    # auto
    if not available:
        print(
            "WARNING: GPU not detected, falling back to CPU "
            "(this will be significantly slower)",
            file=sys.stderr,
        )
    return available


def _preprocess(crop: np.ndarray, steps: tuple[str, ...], upscale: float) -> np.ndarray:
    img = crop
    if img.size == 0:
        return img

    if "grayscale" in steps:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    if "clahe" in steps:
        if img.ndim == 3:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        img = clahe.apply(img)

    if upscale and upscale != 1.0:
        h, w = img.shape[:2]
        img = cv2.resize(
            img, (max(1, int(w * upscale)), max(1, int(h * upscale))),
            interpolation=cv2.INTER_CUBIC,
        )

    return img


class OcrEngine:
    def __init__(self, device: str = "auto"):
        import easyocr

        self.gpu = resolve_device(device)
        self.reader = easyocr.Reader(["en"], gpu=self.gpu)

    def read_region(
        self, crop: np.ndarray, preprocess: tuple[str, ...], upscale: float
    ) -> list[tuple[str, float]]:
        """Returns a list of (text, confidence) pairs detected in the crop."""
        if crop.size == 0:
            return []
        img = _preprocess(crop, preprocess, upscale)
        results = self.reader.readtext(img)
        return [(text, float(conf)) for (_bbox, text, conf) in results]
