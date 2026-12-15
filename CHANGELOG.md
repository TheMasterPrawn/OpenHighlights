# Changelog

All notable changes to this project are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Fixed
- `capture.py`'s `X11FrameSource` no longer hardcodes `monitor_index=1` as
  a guess at the right monitor. It now auto-resolves against GSR's own
  configured replay capture output (`config_ui` ->
  `replay.record_options.record_area_option`), matched against mss's
  per-monitor `output` field (confirmed present on this machine's mss
  10.2.0). Live-verified: resolves to `DisplayPort-0` -> index 1, correct
  2560×1440 frame. Falls back to index 1 if the config is missing or the
  output name doesn't match any connected monitor. Explicit
  `monitor_index` override still works for callers that want to bypass
  auto-resolution.

### Verified
- `capture.py`'s `X11FrameSource` (built on `mss`) live, during an actual
  Fortnite Blitz match: correct 2560×1440 resolution, exact 5 FPS pacing,
  valid BGR frames. Captured frame's killfeed position roughly matches the
  ported `killfeed` region's geometry.
- Live-captured the full-screen defeat/placement summary ("YOU PLACED #6"
  / "ELIMINATED BY \<name\>") during the same session. The original
  `defeat` event's region (`banner_upper_center`) and keywords
  (`"ELIMINATED YOU"`/`"YOU WERE ELIMINATED"`) didn't match this layout at
  all — corrected `profiles/fortnite/profile.json` with a new
  `defeat_summary` region measured from the real frame and the actual
  `"ELIMINATED BY"` keyword.
- Found and corrected the real `elimination` event signal, via screenshots
  taken at the moment of real kills (GSR's own screenshot hotkey, saved to
  `~/Pictures/Fortnite/`). `clipmaker`'s ported `banner_lower_center`
  assumption was wrong for this build — no such banner exists for a normal
  elimination. The real signal is a dedicated "ELIMINATION!" + victim-name
  banner, confirmed at a stable screen position across 4 samples — added
  as the new `elimination_banner` region. Also ruled out matching on the
  ambient killfeed's kill-credit text, since its verb varies by
  weapon/season ("added to the tally", "eliminated", "trampled",
  "notched"). A first-attempt XP toast region was itself found unreliable
  (position shifts when other notifications overlap it) and demoted to a
  documented-but-unused secondary region.
- `trigger.py`'s `SignalTriggerAdapter` end-to-end, live, during a real
  Fortnite Blitz match: PID resolution found exactly one candidate, the
  `SIGUSR1` signal was delivered in 13ms, and a valid 46.5s clip
  (h264 2560×1440 + opus stereo) appeared in `~/Videos/Fortnite/` within
  seconds.
- User raised the GSR replay buffer from 45s to 60s, meeting the ≥55s
  target needed for Victory Royale/Reload Victory's full pre+post window.
- User confirmed the existing manual save hotkey still works fine
  alongside our signal path — no conflict. **Phase 1 steps 1-3 (recorder
  trigger mechanism) are now fully verified, closing out this item.**

### Changed
- `trigger.py`: implemented `SignalTriggerAdapter` for real, no longer a
  stub, after verifying the recorder trigger mechanism against the live
  process tree and the installed GSR man page. Key findings: the spec's
  `pkill -x gpu-screen-recorder` example can never match (15-byte `comm`
  truncation); the correct approach resolves a single PID via cmdline
  (`-replay-storage` marker) before signalling, never a blind pattern
  match; native IPC exists in the installed version but the bundled GUI
  never enables it. `plan.md` §1/§4 updated with full details, including
  that the configured replay buffer is currently only 15s — shorter than
  most of `spec.md` §4's desired pre-event windows, a GSR settings change
  needed independent of the trigger mechanism itself.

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
