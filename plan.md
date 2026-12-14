# OpenHighlights — Development Plan

**Derived from:** `spec.md` v0.2
**Informed by:** proven results from `clipmaker`, `gsrsetup`, and `audiodongles` (sibling projects, same machine)
**Date:** 2026-12-14

This plan turns the spec's roadmap (section 16) into concrete, ordered work,
and folds in facts already established on this machine so Phase 1 doesn't
re-discover them from scratch.

## 1. What the sibling projects already settled

These close out part of spec.md §18 ("Outstanding decisions") before Phase 1
even starts:

- **GPU Screen Recorder is installed via Flatpak** (`com.dec05eba.gpu_screen_recorder`),
  confirmed in `audiodongles/gpu-screen-recorder-ps-link-audio-fix.md`. Config
  lives at `~/.var/app/com.dec05eba.gpu_screen_recorder/config/gpu-screen-recorder/config_ui`.
  **Risk for spec §8:** Flatpak sandboxes the process under `bwrap`. The
  `pkill -USR1 -x gpu-screen-recorder` example in the spec assumes a plain
  process name — this must be verified against the actual process tree
  (`ps -ef | grep gpu-screen-recorder`) before relying on it; the signal may
  need to target a different PID or may not cross the sandbox boundary at all.
  Treat this as the first unknown to resolve, not an assumption.
- **Desktop is X11 / Cinnamon, not Wayland** (confirmed by the misleading
  "Desktop portal capture failed" message in the audiodongles doc, which
  only fires on Wayland-style portal paths and was a red herring there).
  This resolves spec §5/§18's "Wayland or X11" question for v1: **build and
  test the X11 capture path first**; keep the PipeWire/portal path behind the
  same interface for later, don't block MVP on it.
- **Record / Replay / Streaming have independent, easy-to-desync config** —
  GSR's `config_ui` stores separate `audio_inputs` per mode, and stale/dangling
  device references fail silently (recorded silence, not an error). The
  equivalent risk for OpenHighlights: **don't assume a successful trigger
  signal means a file was saved** (spec §8 already says this — the audiodongles
  incident is the concrete precedent for why).
- **systemd `--user enable --now` is not reliable at login on this machine**
  (`gsrsetup` README) — the unit only starts on manual `daemon-reload`, not at
  boot. If OpenHighlights ever ships a background/tray service, use the same
  fix `gsrsetup` landed on: a Cinnamon `autostart/*.desktop` entry that calls
  `systemctl --user start`, not bare `systemctl --user enable`.
- **OCR-only keyword matching, no ML, already works for Fortnite** —
  `clipmaker` ships a working detector using EasyOCR on two fixed screen
  regions with loose keyword matching (`ELIMINATION`, `DOUBLE ELIM`, `VICTORY`),
  no template images at all. This is evidence against spec §6's "OpenCV
  template matching first, OCR later" ordering — **consider starting
  OpenHighlights with OCR as the primary method** (template matching as a
  cheap pre-filter at most), since it's already proven on this exact game.
- **Reusable region geometry.** `clipmaker/profiles/fortnite.json` has
  validated normalised regions for this exact setup:
  - `banner_lower_center` (elimination banners): `x0:0.26 y0:0.62 x1:0.74 y1:0.82`
  - `banner_upper_center` (Victory Royale banner): `x0:0.20 y0:0.06 x1:0.80 y1:0.32`
  - `killfeed` (secondary/metadata only): `x0:0.02 y0:0.46 x1:0.40 y1:0.64`

  Port these as the starting ROIs for the OpenHighlights Fortnite profile
  instead of re-deriving them from scratch — they're already validated
  against real recorded footage on this account/HUD scale.
- **Known, already-accepted limitation:** `clipmaker`'s README documents that
  standard Victory Royale and Reload Victory show an identical banner and
  are *not* distinguishable by image/OCR alone. Spec §6 asks for "game mode
  recognition... where necessary to distinguish Reload victories" — budget
  for this being genuinely hard (a second signal, e.g. OCR'd mode name
  elsewhere in the HUD, or accept the limitation for MVP as clipmaker did).
- **GPU acceleration is optional, not required.** `clipmaker/scripts/setup_rocm.sh`
  and `setup_cuda.sh` show CPU OCR is a fine fallback; only add GPU setup
  scripts if live 5 FPS OCR sampling proves too slow on CPU (measure first,
  per spec §14's performance targets, before building ROCm/CUDA setup).

## 2. Scope decision for v1: fold clip-cutting lessons in, but don't duplicate them

`clipmaker` already does event detection + clipping on **recorded files**.
OpenHighlights' job (per spec §1/§2) is detection on a **live desktop feed**
that triggers GSR's own replay buffer — it must not grow a second encoder.
Where the two projects overlap is the detector/profile logic, not the
clipping logic. Plan: structure `detector.py` / `events.py` in OpenHighlights
so the Fortnite profile and keyword/region approach can be shared or ported
from `clipmaker`, but the output is always "request a replay save," never
a file write.

## 3. Repository scaffold (spec §13, unchanged)

```text
OpenHighlights/
├── main.py
├── capture.py
├── detector.py
├── events.py
├── trigger.py
├── clip_manager.py
├── requirements.txt
├── profiles/
│   └── fortnite/
│       ├── profile.json
│       └── templates/            # only if template matching is kept at all
├── scripts/
│   ├── setup.sh                  # vendor-detecting entry point
│   ├── setup_rocm.sh             # AMD path
│   ├── setup_cuda.sh             # NVIDIA path
│   └── validate_samples.py
├── openhighlights/
│   └── gpu_check.py
├── ui/
│   └── app.py                    # PySide6 tray + diagnostics window
├── tests/
│   ├── screenshots/
│   └── recordings/
├── spec.md
├── plan.md
└── README.md
```

## 4. Phase 1 — Recorder integration and proof of concept

Order matters: verify the recorder link *before* writing any detection code,
since an unusable trigger adapter invalidates everything downstream.

0. **Bootstrap the environment first** using `scripts/setup.sh` (see §10) —
   OCR-based detection needs EasyOCR/torch installed and working before step
   6 below can be tested at all, so this isn't deferrable to Phase 3.
1. **Resolve the Flatpak/signal question.** Inspect the live process tree
   while GSR's replay buffer is running; determine whether `SIGUSR1` reaches
   the real recorder process through the Flatpak sandbox, or whether the
   existing manual shortcut uses a different mechanism (desktop portal
   global shortcut, D-Bus) that should be reused instead. Do this against a
   single verified PID, never a blind `pkill` pattern.
2. Confirm installed GSR version and replay-buffer duration from
   `config_ui` (same file `audiodongles` already located).
3. Validate a manual external trigger alongside the existing shortcut —
   confirm both still work and don't conflict.
4. Implement `capture.py`: X11 desktop/window frame grab first (PipeWire path
   stubbed behind the same interface, not implemented yet).
5. Port the `banner_upper_center` region from `clipmaker`'s Fortnite profile
   and reuse it for the Victory Royale ROI.
6. Implement detection-only mode (log + confidence score, no trigger) using
   OCR keyword matching on that region (reuse `clipmaker.ocr` approach/deps —
   `easyocr`/`opencv-python` — rather than building template matching first).
7. Wire a confirmed Victory Royale detection to a real replay-save request
   through the Phase 1.1 trigger mechanism.
8. Add debounce so a persistent banner only triggers once.
9. Confirm an actual output file appears from GSR, and benchmark CPU/latency
   against spec §14's targets (<3% FPS hit, <500 ms recognition latency,
   <5% CPU, <300 MB memory).

**Phase 1 exit criterion (= spec §17 MVP):** a real Victory Royale in a live
Fortnite session triggers exactly one GSR replay save, with detection-only
mode and logs working, and the manual shortcut still unaffected.

## 5. Phase 2 — Fortnite event recognition

1. Add elimination / double / triple elimination using the
   `banner_lower_center` ROI and keyword set already proven in `clipmaker`
   (`ELIMINATION`/`ELIMINATED`, `DOUBLE ELIM`, `TRIPLE ELIM`).
2. Add Reload Victory and player-defeat detection; explicitly decide whether
   to accept clipmaker's documented limitation (Reload vs. standard Victory
   indistinguishable by banner) for v1, or invest in a second signal.
3. Build the correlation engine per spec §7: debounce, grouping window,
   deadline extension, priority supersession, cooldowns.
4. Validate across HUD scales/resolutions using labelled screenshots —
   follow `clipmaker/scripts/validate_samples.py` as the pattern for a
   repeatable `scripts/validate_samples.py` in this repo, against
   `tests/screenshots/` and `tests/recordings/`.

## 6. Phase 3 — Clip management and desktop interface

1. Optional metadata/renaming per spec §10, guarded against renaming
   in-progress writes or misattributing manual recordings.
2. Profile config + diagnostics GUI — see §11 for full scope; this phase
   builds the diagnostics/status window first.
3. Tray operation + desktop notifications. If any part of this needs a
   background service, apply the `gsrsetup` autostart fix proactively
   (Cinnamon `.desktop` entry invoking `systemctl --user start`) rather than
   relying on `systemctl --user enable`, which is already known to fail at
   login on this machine.

## 7. Phase 4 — Optimisation and release

1. Build the PipeWire/portal capture path (deferred from Phase 1) and
   validate on Wayland if/when needed.
2. Tune recognition accuracy/resource usage against the Phase 1 benchmark
   numbers, not fresh guesses.
3. Document recorder compatibility (Flatpak path, config file location,
   per-mode audio/trigger quirks) alongside packaging.

## 8. Remaining open questions (narrowed from spec §18)

- Exact mechanism for the existing manual replay-save shortcut (needed to
  answer the Flatpak/SIGUSR1 question in Phase 1 step 1).
- Reload Victory vs. standard Victory disambiguation: accept the limitation
  or solve it.
- Final name/licence/packaging — unchanged from spec, not urgent for MVP.

## 9. Testing strategy

Adopt `clipmaker`'s pattern directly: a `scripts/validate_samples.py` that
runs detection against a labelled set of `tests/screenshots/` (positive
events, menus, spectator mode, ordinary gameplay) and reports recall/false
positives, matching spec §15's acceptance targets (≥95% recall, <1 false
trigger/hour). Mock the trigger adapter for unit tests so detection logic
can be tested without a live GSR instance.

## 10. Installation & setup (AMD + NVIDIA)

Choosing OCR (EasyOCR) as the primary recognition method (§1) means torch's
GPU backend is a real dependency, not a nice-to-have, so the install story
needs to handle both vendors properly from Phase 1 — not be bolted on later.
Reuse `clipmaker`'s setup scripts as a direct template; they're already
proven on this exact pair of GPUs (AMD RX 9060 XT / ROCm, NVIDIA RTX 5060 Ti
/ CUDA) and already encode the failure modes worth avoiding:

- **One vendor-detecting entry point, `scripts/setup.sh`**, that runs
  `lspci`, picks AMD or NVIDIA, and dispatches to `setup_rocm.sh` /
  `setup_cuda.sh`. Clipmaker doesn't have this top-level dispatcher — add
  it here so install is one command instead of "read the README and pick
  the right script yourself."
- **Never run as root.** Both scripts must refuse `EUID == 0` up front and
  escalate internally per-step (`sudo` only around `usermod`/`apt`/driver
  install). This is a hard-won fix in `clipmaker`, not a style choice —
  running the whole script under `sudo` previously left `.venv` partially
  root-owned and broke `pip install` afterwards for the normal user. Keep
  `scripts/fix_venv_ownership.sh` as the recovery path for exactly that.
- **AMD path (`setup_rocm.sh`):** detect the card via `lspci`, add the user
  to `render`/`video` groups (note in output that this needs a new shell or
  `newgrp render`), install the ROCm userspace stack via `amdgpu-install` if
  `rocminfo` isn't already present, verify `rocminfo` sees a `gfx` arch,
  then install a ROCm-matched `torch`/`torchvision` into `.venv`. Resolve
  the ROCm version/package dynamically rather than hardcoding a URL —
  `clipmaker`'s ROCm download link already needed updating once.
- **NVIDIA path (`setup_cuda.sh`):** detect the card via `lspci`, check
  `nvidia-smi`; if no working driver, `sudo ubuntu-drivers install` and stop
  with an explicit "reboot, then re-run" message rather than continuing in a
  half-initialized state. Resolve the newest published CUDA build tag from
  `download.pytorch.org/whl/torch/` dynamically (same reasoning as above —
  `clipmaker` hardcoded a tag once and it went stale). The pip wheel bundles
  its own CUDA runtime, so no separate system toolkit install is needed.
- **Verification, not assumption:** every setup path ends by running a
  `gpu_check` module (port `clipmaker/clipmaker/gpu_check.py` almost as-is —
  it prints torch/CUDA/HIP versions, confirms `torch.cuda.is_available()`,
  and times a matmul on CPU vs. GPU so a misconfigured "available but not
  actually used" state doesn't go unnoticed, e.g. a GPU that's present but
  thermally throttled or shadowed by a CPU-only torch wheel reinstalled by
  an unrelated `pip install`/upgrade later).
- **CPU fallback stays first-class.** Per §1, don't build the GPU scripts
  before confirming CPU-only OCR is actually too slow at the target 5 FPS —
  measure against spec §14's targets first. If CPU is adequate, GPU setup
  becomes a pure performance option, not a blocker to running the app at
  all, same as it is in `clipmaker`.

## 11. UI scope

Spec §11 treats the Qt interface as a late, lightweight add-on. Elevate it:
plan for it as a real deliverable, built incrementally alongside detection
rather than bolted on in Phase 3.

- **Phase 1 (text-only):** detection-only mode's log output (spec §11's
  illustrative `[18:21:04] Elimination detected  Confidence: 97%` lines) is
  the de facto "UI" for the proof of concept — keep it clean and structured
  (e.g. one log line per event, machine-parseable) since it will be read
  directly during early testing, before any GUI exists.
- **Phase 3 (PySide6 diagnostics window):** active profile, recorder
  availability (including whether the Flatpak/signal path from §4 step 1
  resolved to something usable), detection on/off, last N events with
  confidence, a live region-of-interest preview (crop + OCR text overlay —
  directly useful for re-tuning the ported `clipmaker` ROIs in §1 against
  this game's actual HUD), and per-event enable toggles with pre/post-event
  timing fields from the profile JSON.
- **Tray + notifications:** minimal tray icon (pause/resume detection,
  open diagnostics window, quit), optional desktop notification per
  confirmed trigger. Must not require the main window to stay open.
- **Explicitly out of scope for the UI:** any GSR recording-quality control
  (codec, bitrate, output directory) — those stay in GPU Screen Recorder's
  own UI per spec §2's ownership table. OpenHighlights' UI only ever shows
  recorder *status*, never recorder *configuration*.
- **Packaging note:** a `ui/app.py` entry point separate from the headless
  `main.py` CLI lets detection-only/background operation keep working
  without Qt installed, matching clipmaker's `--dry-run` pattern of keeping
  the core pipeline usable headless.
