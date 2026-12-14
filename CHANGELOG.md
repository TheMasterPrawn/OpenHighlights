# Changelog

All notable changes to this project are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- Repository scaffold per `plan.md` §3/§10/§11: top-level pipeline modules
  (`main.py`, `capture.py`, `detector.py`, `events.py`, `trigger.py`,
  `clip_manager.py`) as documented stubs, each with a `TODO` tied to the
  plan phase that implements it.
- `profiles/fortnite/profile.json` with regions ported from `clipmaker`'s
  validated Fortnite profile and event timings from `spec.md` §4.
- `openhighlights/gpu_check.py`, ported from `clipmaker`'s proven GPU
  verification smoke test.
- `scripts/setup.sh`, `setup_rocm.sh`, `setup_cuda.sh`, and
  `fix_venv_ownership.sh` — vendor-detecting install flow for AMD (ROCm)
  and NVIDIA (CUDA), ported from `clipmaker`'s scripts.
- `scripts/validate_samples.py` stub for the detection-accuracy test
  harness described in `plan.md` §9.
- `ui/app.py` stub for the Phase 3 PySide6 diagnostics/tray UI
  (`plan.md` §11), kept separate from `main.py` so headless operation
  doesn't require Qt.
- `requirements.txt`, `.gitignore`, `tests/screenshots/`,
  `tests/recordings/`, and `profiles/fortnite/templates/<event>/`
  placeholder directories.
- This changelog.

## 2026-12-14

### Added
- `README.md`.
- `spec.md` — initial application specification.
- `plan.md` — phased development plan derived from the spec, incorporating
  proven patterns from the sibling `clipmaker`, `gsrsetup`, and
  `audiodongles` projects (OCR-based detection, GPU setup scripts,
  Flatpak/signal risk, X11/Cinnamon environment, autostart fix).
- Git repository initialised and pushed to
  `github.com/TheMasterPrawn/OpenHighlights`.
