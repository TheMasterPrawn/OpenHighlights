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

- **GPU Screen Recorder is installed via Flatpak** (`com.dec05eba.gpu_screen_recorder`,
  app version 7.0.1, internal `gpu-screen-recorder` CLI binary version 6.2.3),
  confirmed in `audiodongles/gpu-screen-recorder-ps-link-audio-fix.md`. Config
  lives at `~/.var/app/com.dec05eba.gpu_screen_recorder/config/gpu-screen-recorder/config_ui`.

  **2026-12-14 update — trigger mechanism verified against the live process
  tree and the installed man page (`plan.md §4 step 1` done, findings below
  feed directly into `trigger.py`):**

  - **The spec's example command is broken, but not for the reason assumed.**
    Flatpak sandboxing turned out not to be the problem — `gsr-ui` and the
    actual `gpu-screen-recorder` binary it spawns are visible as ordinary
    processes on the host `ps -ef` (no PID-namespace isolation observed).
    The real bug: **Linux truncates `/proc/<pid>/comm` to 15 bytes**, so
    `gpu-screen-recorder` (19 chars) is never an exact match — `pgrep -x
    gpu-screen-recorder` reliably returns nothing and `pgrep` even warns
    about this. Confirmed live: `pgrep -x gpu-screen-recorder` → no match,
    `/proc/<pid>/comm` for the real recorder process reads `gsr-global-hotk`
    / `gsr-game-tracke` for its helper processes (same 15-byte truncation).
  - **The installed man page gives the actually-correct command**, and it
    differs from the spec's: `pkill -SIGUSR1 -f "^gpu-screen-recorder"` —
    note `-f` (match against the full cmdline, not the truncated comm) with
    a `^`-anchored pattern. Use this form, not `-x`.
  - **But `-f` matching alone is still unsafe**, confirmed from
    `audiodongles/gsr_launch.log`: the identical `gpu-screen-recorder`
    binary is also invoked transiently for `--info`, `--list-capture-options`,
    and screenshots (`-o ....jpg`) — all of which start with the same
    `^gpu-screen-recorder` prefix. A blind `pkill -f` during one of those
    windows would match more than the long-running replay process. The
    adapter must resolve a specific PID first — filter candidates by cmdline
    containing `-replay-storage` (only present on the real replay-mode
    invocation) — then signal that PID directly, never a pattern match alone.
  - **Native IPC (`-ipc <socket_path>`, preference-order item 1) exists in
    this exact installed version** — man page confirms a `save-replay`
    command over a unix socket with an arbitrary `seconds` field and a reply
    containing the saved file path, which would cleanly satisfy spec §4's
    per-event-type pre-event durations (15/25/35/45s) instead of being stuck
    with one fixed buffer. **However it's unusable as currently set up**:
    `config_ui` has no `ipc` key anywhere — the bundled GUI never passes
    `-ipc` to the recorder it launches, and there's no GUI setting to turn
    it on. IPC stays a documented "if a future GUI version exposes it"
    option, not something to build against now.
  - **The existing manual shortcut is a global hotkey, not a signal or
    socket caller directly.** `replay.save_hotkey` etc. are configured in
    `config_ui`; a separate `gsr-global-hotkeys` process (statically linked,
    running as **root** — needs raw `/proc/bus/input/devices` access, per
    its strings output) detects the keypress and reports it to its parent
    `gsr-ui` process over stdin/stdout, which is presumably what actually
    signals the recorder. OpenHighlights' own `SignalTriggerAdapter` runs as
    the normal user and only needs to signal a same-user process — no root
    required for *that* part.
  - **Unrelated but load-bearing: the replay buffer is currently configured
    for only 15 seconds** (`config_ui` → `replay.time = 15`, matching
    `-r 15` in the historical launch log). The buffer needs to cover each
    event's *full* desired window (pre + post, not just pre) since the
    post-event seconds are captured by delaying the save call, not by the
    recorder continuing past it — so the real minimum is spec §4's largest
    **total**, 55s (Victory Royale/Reload Victory: 45 pre + 10 post), not
    45s. **This is a GSR settings change the user needs to make
    (increase Replay → Buffer time to ≥55s, e.g. 60s), independent of and
    prior to any trigger-adapter work** — no signal or IPC call can save
    footage the buffer never retained.
  - **This also answers "can I get a 15-20s clip out of a 60s buffer?":
    not directly.** Without IPC (unusable here, see above), `SIGUSR1`
    always saves the *entire* configured buffer as one file — there's no
    way to ask the recorder itself for only the last 15-20 seconds except
    via the fixed `SIGRTMIN+1`/`+2` presets (exactly 10s / 30s, not
    15-20s). Getting a precise 15-20s elimination clip out of a 60s buffer
    needs a trim step after saving (`clip_manager.py`, Phase 3 — e.g.
    `ffmpeg -sseof -20 -i replay.mp4 -c copy clip.mp4` for a lossless
    last-20s trim). Not required for this round of testing, which is only
    checking that the resolved-PID signal path produces a file at all.
  - **Done 2026-12-14, live end-to-end test during a real Fortnite Blitz
    match.** `trigger.py`'s `find_replay_recorder_pid()` resolved exactly
    one candidate PID from the live process tree with no ambiguity;
    `SignalTriggerAdapter.request_replay_save()` delivered `SIGUSR1` in
    13ms; a new file appeared in `~/Videos/Fortnite/` within seconds —
    valid h264 2560×1440 + opus stereo, `ffprobe`-confirmed duration 46.5s
    against the buffer setting at the time (45s; slightly over from
    encoder pipeline flush). `saved_path` in the result was `None` as
    expected (only IPC reports a path). **`trigger.py` is now verified
    working, not just implemented.** User has since raised the buffer to
    60s (≥55s target met) and confirmed the existing manual save hotkey
    still works fine alongside our signal path — **both open items from
    this section are now closed.**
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
1. ~~Resolve the Flatpak/signal question.~~ **Done 2026-12-14 — see §1.**
   Verified against the live process tree and the installed man page:
   Flatpak sandboxing was never the actual blocker (processes are visible
   on the host); the spec's `pkill -x` example fails purely from Linux's
   15-byte `comm` truncation. The man-page-documented command is
   `pkill -SIGUSR1 -f "^gpu-screen-recorder"`, but even that must resolve a
   specific PID first (filter by `-replay-storage` in the cmdline) before
   signalling, since the same binary runs transiently for `--info`,
   `--list-capture-options`, and screenshots. Native IPC exists in this
   version but the bundled GUI never passes `-ipc`, so it's not usable yet.
   Implement `trigger.py`'s `SignalTriggerAdapter` against this now —
   resolve PID via cmdline filter, signal with `-f`, never blind `-x`.
2. ~~Confirm installed GSR version and replay-buffer duration~~ **Done
   2026-12-14** — CLI binary 6.2.3, app 7.0.1, `replay.time` was 15s,
   confirmed live at 45s during testing, and **raised to 60s by the user
   on 2026-12-14** — the ≥55s target is now met. Saved clips come out
   ~60s long until a post-save trim step exists (Phase 3) — `SIGUSR1`
   saves the whole buffer, there's no way to ask for just the last 15-20s
   without IPC.
3. ~~Validate a manual external trigger alongside the existing shortcut~~
   **Done 2026-12-14** — `SignalTriggerAdapter` produced a real saved file
   during an actual Fortnite Blitz match (see §1), and the user confirmed
   the existing manual save hotkey still works fine after our signal path
   has fired. No conflict observed.
4. ~~Implement `capture.py`: X11 desktop/window frame grab~~ **Done
   2026-12-14** — `X11FrameSource` built on `mss`, live-tested during an
   actual Fortnite Blitz match: correct 2560×1440 resolution (matches
   GSR's `-w DisplayPort-0`), exact 5 FPS pacing (0.2s inter-frame
   intervals), BGR `numpy` arrays ready for OpenCV/EasyOCR. Bonus
   confirmation: the captured frame's ambient killfeed sits at roughly
   y≈0.44-0.48 of frame height, closely matching the ported `killfeed`
   region's `y0:0.46` — early signal the ported geometry is in the right
   neighborhood. PipeWire path remains a Phase 4 stub, as planned.
   **2026-12-15 follow-up, closed the monitor_index TODO**: rather than
   assuming index 1 is "the right" monitor, `resolve_monitor_index` now
   matches mss's per-monitor `output` field (mss 10.2.0 exposes xrandr
   output names directly on Linux — no manual xrandr geometry-matching
   needed) against GSR's own configured capture target, read straight
   from `config_ui` -> `replay.record_options.record_area_option`
   (live-confirmed value: `"DisplayPort-0"`). Live-verified round trip
   resolves to index 1, correct 2560×1440 frame; falls back to 1 if the
   config is missing or the name doesn't match any connected monitor.
   Correct by construction on any monitor layout now, not just this one.
5. **Testing-order change (user's call, 2026-12-14): eliminations before
   Victory Royale.** Blitz mode produces many eliminations per short
   match, versus one Victory Royale per full match — de-risk the OCR
   pipeline against the elimination event first, then validate
   `banner_upper_center` (Victory Royale) and Reload Victory separately
   once the pipeline is proven. Spec §17's MVP still formally targets
   Victory Royale; this only changes build/test order, not the MVP
   definition.
   **Ground-truth session completed 2026-12-14** (screenshots taken at the
   moment of real in-match kills, via GSR's own screenshot hotkey, saved
   to `~/Pictures/Fortnite/`): `clipmaker`'s ported `banner_lower_center`
   assumption was **wrong for this build** — there is no large
   center-screen banner for a normal elimination at all. Found and
   measured the real signal instead, the **`elimination_banner`** region
   (a dedicated "ELIMINATION!" + victim-name banner, confirmed stable
   across 4 samples) — `profiles/fortnite/profile.json` corrected
   accordingly (see its `_note` fields for full detail). Also ruled out
   the ambient killfeed's own kill-credit text as a keyword source — the
   verb varies by weapon/season ("added to the tally", "eliminated",
   "trampled", "notched"), not just one canonical string. A first attempt
   at a right-side XP toast region was itself superseded after a 3rd
   sample showed its position isn't fixed (shifts when other
   notifications like a level-up banner are also on screen) — documented
   as an unreliable secondary region, not used by any event.
6. ~~Implement detection-only mode (log + confidence score, no trigger)
   using OCR keyword matching, starting on `elimination_banner`/
   elimination~~ **Done and live-verified 2026-12-15** against a real
   Fortnite Blitz match -- `ocr.py` (ported from `clipmaker.ocr`) +
   `detector.py`'s `detect_in_frame`/`ocr_all_regions`/
   `hits_from_region_texts`, wired end-to-end through `main.py`'s
   detect-only mode. Along the way: corrected the `elimination` event's
   inherited `confidence_threshold` (0.90 -> 0.6 -- real OCR confidences
   on all 3 ground-truth samples were below the old value, so none would
   ever have fired); found and fixed a GPU-contention bug where
   continuous EasyOCR GPU calls stuttered/hung the game regardless of
   polling rate, via a new OpenCV template-match pre-filter
   (`Region.pre_filter`) that gates the expensive OCR call behind a
   near-free check for the banner's fixed-position skull icon; and pulled
   step 8's debounce forward (see below) once it turned out to be a
   performance requirement, not just a dedup nicety. End state: detected
   events matched the real kill count in a live match, frame-rate impact
   reduced to one small stutter per kill (from an earlier full
   application hang). See CHANGELOG.md for the full blow-by-blow,
   including the two rejected fixes (CPU-only Tesseract, HSV color
   pre-filter). **Victory Royale extended and validated 2026-12-15**
   against 8 real user-supplied recordings (`samples/*.DVR.mp4`) rather
   than a live win -- less frequent/deterministic to get live than a
   kill, and the user had labelled clips on hand. Same two problems as
   elimination, found again: `confidence_threshold` (0.95 -> 0.3, real
   confidences ranged 0.33-0.85) and a `pre_filter` needed (this banner
   is visible 4+ seconds, even longer than elimination_banner's ~1s, so
   the GPU-stutter risk is worse, not better, without one). Also found
   clipmaker's ported grayscale+1.5x preprocessing was actively wrong for
   this banner's clean graphic style -- raw color read it far more
   reliably. Full pipeline re-validated against all 8 samples: 4/4 "Win"
   clips produced a confirmed hit (including one with a heavy encoding
   glitch), 0/4 Elimination/Double/Triple clips false-positived. Timing
   set to 20s pre/10s post per the user's request. **Not yet live-fired
   against an actual in-match win** -- validated offline against
   recordings only, still open before this event can be considered as
   proven as `elimination` is.
7. ~~Wire a confirmed detection to a real replay-save request through the
   already-verified trigger mechanism (§1/§4 steps 1-3).~~ **Done and
   live-verified 2026-12-15** -- `main.py` calls `SignalTriggerAdapter` on
   a confirmed hit (refusing to run live if no single verified recorder
   process is found). Pulled a chunk of Phase 3's `clip_manager.py`
   forward alongside this at the user's request: a 16s clip (10s
   pre/6s post, down from the ported 15/5) suits mobile short-form upload
   better, so `main.py` now delays the signal by `post_event_seconds`
   after detection (letting the buffer accumulate real post-roll) and
   `clip_manager.trim_clip` keeps exactly that window via a lossless
   `ffmpeg -sseof` stream copy -- see CHANGELOG.md. Verified live: 3 real
   kills each produced a `..._clip.mp4`, `ffprobe`-confirmed at exactly
   16.000000s.
8. ~~Add debounce so a persistent banner only triggers once.~~ **Minimal
   version done 2026-12-15**, pulled forward from its original position
   after step 7 -- live testing showed it was needed for frame-rate
   reasons, not just to avoid duplicate log lines. Implemented as a
   per-region cooldown in `main.py` (using `profile.json`'s existing
   `grouping.cooldown_seconds`), not yet the full correlation engine
   (grouping window, deadline extension, priority supersession) that
   `events.py`'s `correlate()` stub still describes -- that's still a
   Phase 2 item (§5 step 3) once more than one event type is live
   simultaneously.
9. Confirm an actual output file appears from GSR, and benchmark CPU/latency
   against spec §14's targets (<3% FPS hit, <500 ms recognition latency,
   <5% CPU, <300 MB memory).

**Phase 1 exit criterion (= spec §17 MVP):** a real Victory Royale in a live
Fortnite session triggers exactly one GSR replay save, with detection-only
mode and logs working, and the manual shortcut still unaffected.

## 5. Phase 2 — Fortnite event recognition

1. ~~Add elimination / double / triple elimination using the
   `banner_lower_center` ROI and keyword set already proven in
   `clipmaker`~~ **Done 2026-12-15, ahead of this phase** -- turned out
   `banner_lower_center` was the wrong region (never used by any event in
   the end); double/triple both use the already-validated
   `elimination_banner` region instead, each with its own keyword and
   `pre_filter` template. Validated against real recorded double/triple
   elim footage (`samples/*.DVR.mp4`), not live play. See CHANGELOG.md.
2. ~~Add Reload Victory and player-defeat detection; explicitly decide
   whether to accept clipmaker's documented limitation (Reload vs.
   standard Victory indistinguishable by banner) for v1, or invest in a
   second signal.~~ Reload Victory **done 2026-12-15** (also ahead of
   this phase) -- accepted the documented limitation for v1, both
   `victory_royale`/`reload_victory` fire together off the identical
   banner, same as clipmaker. `defeat` (player-defeat) was already done
   earlier (plan.md §4 step 5, 2026-12-14) -- not yet live-verified or
   validated against a recorded sample either way.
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
