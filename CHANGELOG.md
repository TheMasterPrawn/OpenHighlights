# Changelog

All notable changes to this project are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- Victory Royale (`banner_upper_center`) validated against 8 real
  user-supplied Fortnite recordings (`samples/*.DVR.mp4`, not live
  footage -- plan.md's step 5/6 testing order moved from "eliminations
  live, then Victory Royale live" to "Victory Royale against recorded
  samples", since the user had labelled clips on hand and getting a live
  win is far less frequent/deterministic than getting a live kill):
  - `preprocess`/`upscale` changed -- clipmaker's ported grayscale+1.5x
    upscale was tuned for a noisier banner style and actively hurt this
    one; raw color, no upscale read "Victory" far more reliably (e.g.
    0.82 vs 0.57 confidence on one sample).
  - `confidence_threshold` lowered 0.95 -> 0.3, same miscalibration
    pattern as `elimination`'s fix -- real confidences on the 3 clean
    "Win" clips ranged 0.33-0.85 (wider/lower than elimination's
    0.72-0.89), one clip's best read only 0.33. Validated against 51
    negative samples across 6 different clips with zero false
    "VICTORY"/"ROYALE" substring matches at any confidence -- the keyword
    match is the real filter here, not this threshold.
  - Added a `pre_filter` (the banner's "#1" numeral icon,
    `templates/victory_hash1.png`) -- this banner stays visible 4+
    seconds (vs. elimination_banner's ~1s), so an un-gated OCR call would
    reproduce the GPU-stutter bug even worse than before. Validated: 13
    positive frames scored 0.93-1.00 (except 2 boundary frames where the
    banner was still animating in/out, correctly near-zero), 51 negative
    frames across 6 clips maxed at 0.28 -- clean separation.
  - Full pipeline (gate + OCR + threshold + keyword) re-validated end to
    end: all 4 "Win" clips produced >=1 confirmed hit (including a 4th
    clip with a heavy chromatic-aberration encoding glitch that initially
    broke OCR entirely), zero false positives on 4 Elimination/Double/
    Triple Elimination clips.
  - `pre_event_seconds`/`post_event_seconds` changed from the ported
    45/10 to 20/10 (30s clip) per the user's request -- shorter than
    ported but longer than `elimination`'s 10/6, since a win is a bigger/
    rarer moment worth more lead-up. Not yet live-triggered against an
    actual in-match win (only validated against recorded samples/an
    offline detection pass) -- still TODO per plan.md step 6/7's closing
    criterion for this event.
- Phase 1 step 7 (trigger wiring) done and live-verified 2026-12-15:
  `main.py` now calls `trigger.py`'s `SignalTriggerAdapter` on a confirmed
  hit instead of only logging it, refusing to run live (requiring
  `--detect-only`) if no single verified replay-recorder process is found.
- `clip_manager.py` implemented (`resolve_clip_directory`,
  `find_newest_clip`, `wait_until_stable`, `trim_clip`) -- pulled forward
  from its original Phase 3 slot at the user's request for a tighter clip
  window suited to mobile short-form upload. Since `SIGUSR1` always saves
  the *entire* replay buffer (no IPC available, per trigger.py), `main.py`
  now delays the signal by the event's `post_event_seconds` after
  detection so the buffer accumulates real post-roll first, which means
  the desired clip is always exactly the last
  `pre_event_seconds + post_event_seconds` of whatever GSR saves --
  `clip_manager.trim_clip` keeps just that via a lossless `ffmpeg -sseof`
  stream copy, writing a new `..._clip.mp4` sibling file and never
  touching GSR's own original save. `elimination`'s timing changed from
  the ported 15/5 to 10/6 (a 16s clip) per the user's request. Verified
  live: 3 real kills in one match each produced a `..._clip.mp4` within a
  few seconds, `ffprobe`-confirmed at exactly 16.000000s duration.
- `detector.py`'s `detect_in_frame`/`ocr_all_regions`/`hits_from_region_texts`
  (plan.md §4 step 6) implemented -- one OCR pass per frame over the
  regions an enabled event actually needs, then keyword/confidence
  matching. `restrict_to_events` lets a caller (e.g. `main.py
  --only-events`) narrow a run to specific events without editing the
  profile file.
- `main.py`'s detect-only mode is wired up end-to-end: `capture.py` ->
  `detector.py`, logging hits in the spec's illustrative
  `[HH:MM:SS] <Label> detected  Confidence: NN%` format. Live triggering
  (plan.md §4 step 7) still refuses to run (`--detect-only` is required)
  until `trigger.py` is wired in.
- **Live-verified against a real Fortnite Blitz match on 2026-12-15**,
  including the problems found and fixed along the way:
  - Confirmed `elimination_banner`'s OCR text ("ELIMINATIONI" -- EasyOCR
    reads the banner's "!" as "I", still matches the "ELIMINATION"
    keyword substring) and found the `elimination` event's inherited
    `confidence_threshold: 0.90` was miscalibrated -- real confidences on
    all 3 ground-truth samples (0.72/0.83/0.89) were all below it, so
    *none* would ever have fired. Lowered to 0.6.
  - **Found and fixed a real GPU-contention bug**: running EasyOCR on the
    GPU continuously (one call per sample) stuttered Fortnite badly enough
    to trip its hang-watchdog once and visibly tank frame rate at any
    polling rate tested (down to 1fps) -- each OCR call needs ~200ms of
    GPU time regardless of frequency, long enough on its own to stall the
    game's rendering on the same GPU. Root-caused via `rocm-smi`/`nvtop`
    (GPU pegged near 100%, our process's CPU% spiking in lockstep).
  - Tried and rejected two fixes before landing on the real one: CPU-only
    Tesseract OCR (missed/split the banner text on 2 of 3 real samples --
    not reliable enough on this stylised font) and a plain HSV
    color-based pre-filter (terrain color isn't reliably separable from
    the banner's colors across samples).
  - **Landed fix**: `Region.pre_filter` (new `PreFilter` dataclass,
    `detector._passes_pre_filter`) -- a near-free OpenCV `matchTemplate`
    gate against the banner's fixed-position skull icon
    (`profiles/fortnite/templates/elimination_skull.png`), so the
    expensive OCR call only runs when a banner is actually plausibly on
    screen. Validated clean separation across all 6 ground-truth samples
    (scores 0.69-1.00 positive vs. -0.27-(-0.14) negative). One early
    version of this had `bbox_pct` sized to exactly match the template,
    which intermittently produced a 1px-undersized crop depending on
    float rounding and silently fell through to the fail-open path on 2 of
    3 negative samples during validation -- fixed by padding the search
    bbox ~6px beyond the template's own size so `matchTemplate` has room
    to slide.
  - Even with the gate, a real banner stays on screen for ~1s -- long
    enough for ~5 back-to-back 5fps frames to each independently pass the
    gate and run a full OCR call, stacking into a multi-second GPU burst
    and a visible frame-rate drop right at the kill moment. Added a
    cooldown suppression (`ocr_all_regions`'s `suppress` param, tracked in
    `main.py`) using the profile's existing `grouping.cooldown_seconds`
    (2.0s) so one real kill costs one OCR call, not five -- this is
    effectively plan.md §4 step 8's debounce, pulled forward because it
    turned out to be a performance requirement, not just a dedup nicety.
  - End state: detection matched real kill count in a live match (~8
    clusters observed, user confirmed they matched), and frame-rate impact
    is down to "a tiny stutter" on the kill moment itself, from an
    earlier full application hang.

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
