# OpenHighlights

Lightweight, offline gameplay event detection for Linux, inspired by NVIDIA
Highlights. Watches the desktop for recognisable in-game events (eliminations,
Victory Royale, ...) and asks an already-running GPU Screen Recorder instance
to save its replay buffer — it does not record or encode video itself.

Initial target: Fortnite, on AMD and NVIDIA GPUs.

## Status

Repository scaffold only — pipeline modules are documented stubs, not a
working pipeline yet. See [`spec.md`](spec.md) for the full application spec,
[`plan.md`](plan.md) for the phased development plan (including lessons
ported from the sibling `clipmaker`, `gsrsetup`, and `audiodongles` projects),
and [`CHANGELOG.md`](CHANGELOG.md) for a running history of changes.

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

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./scripts/setup.sh   # optional: detects AMD/NVIDIA and installs a GPU-accelerated torch build
```

`scripts/setup.sh` detects the installed GPU via `lspci` and dispatches to
`scripts/setup_rocm.sh` (AMD) or `scripts/setup_cuda.sh` (NVIDIA); CPU-only
OCR works without it. See [`plan.md`](plan.md) §10 for details.

## Licence

Proposed GPL-3.0, not final.
