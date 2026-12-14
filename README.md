# OpenHighlights

Lightweight, offline gameplay event detection for Linux, inspired by NVIDIA
Highlights. Watches the desktop for recognisable in-game events (eliminations,
Victory Royale, ...) and asks an already-running GPU Screen Recorder instance
to save its replay buffer — it does not record or encode video itself.

Initial target: Fortnite, on AMD and NVIDIA GPUs.

## Status

Pre-implementation. See [`spec.md`](spec.md) for the full application spec
and [`plan.md`](plan.md) for the phased development plan, including lessons
ported from the sibling `clipmaker`, `gsrsetup`, and `audiodongles` projects
(proven OCR-based event detection, GPU setup scripts, and GPU Screen Recorder
integration quirks).

## Design

- GPU Screen Recorder owns all video/audio capture, encoding, and the replay
  buffer. OpenHighlights only samples the desktop for recognition and
  requests replay saves — see spec §2 for the full ownership split.
- Detection is OCR/template-match based (OpenCV + optional Tesseract/EasyOCR),
  not machine learning, driven by per-game JSON profiles so new games are
  additive, not core-logic changes.
- Detection-only mode (log events, no triggers) is a first-class feature for
  safely testing new profiles.

## Setup

Not yet implemented — planned as a vendor-detecting `scripts/setup.sh` that
dispatches to an AMD (ROCm) or NVIDIA (CUDA) path depending on the installed
GPU, per [`plan.md`](plan.md) §10.

## Licence

Proposed GPL-3.0, not final.
