# OpenHighlights — Application Specification

**Version:** 0.2 — Revised draft  
**Date:** 2026-12-14  
**Platform:** Linux, initially AMD GPU  
**Initial game:** Fortnite  
**Working name:** OpenHighlights  
**Proposed licence:** GPL-3.0 (not final)

## 1. Purpose

OpenHighlights is a lightweight, offline gameplay event detection and automation application inspired by NVIDIA Highlights. It detects visible gameplay events and requests that an existing GPU Screen Recorder installation save its replay buffer.

GPU Screen Recorder is already working on the target machine, including a manual replay-save shortcut. OpenHighlights must preserve that setup. It is not a video recorder and must not implement its own video or audio encoding pipeline.

## 2. Scope and responsibilities

| Function | Owner |
|---|---|
| Video and audio capture, encoding, replay buffer | GPU Screen Recorder |
| Recording quality, codec, output directory and manual shortcut | GPU Screen Recorder |
| Desktop frame sampling for recognition | OpenHighlights |
| Event recognition, classification and correlation | OpenHighlights |
| Automatic replay-save requests | OpenHighlights |
| Optional clip naming and metadata | OpenHighlights |
| Game profiles and diagnostics | OpenHighlights |

OpenHighlights must not start, stop, reconfigure or replace the recorder without explicit user authorisation. No cloud services are required.

## 3. Architecture

```mermaid
flowchart TD
    G[Fortnite desktop output] --> S[Screen frame sampling]
    G --> R[Existing GPU Screen Recorder]
    S --> D[OpenCV and optional OCR]
    D --> E[Event classification and correlation]
    E --> T[Replay trigger adapter]
    T --> R
    R --> V[Saved video]
    V --> M[Optional clip metadata and naming]
```

The recognition and recording systems operate independently. Sampling frames for recognition does not mean maintaining a second video recording buffer.

## 4. Initial event support

| Event | Desired pre-event footage | Post-event delay | Desired total |
|---|---:|---:|---:|
| Elimination | 15s | 5s | 20s |
| Double elimination | 25s | 5s | 30s |
| Triple elimination | 35s | 5s | 40s |
| Victory Royale | 45s | 10s | 55s |
| Reload victory | 45s | 10s | 55s |
| Player death / defeat | 15s | 5s | 20s |

These are proposed configurable values, not Fortnite defaults. If the recorder only supports fixed-length replay saves, the MVP shall use the existing buffer duration and configurable trigger delay. Exact event-specific lengths are optional future functionality. The buffer must be long enough to retain the desired pre-event footage until the save request.

## 5. Screen acquisition

- Support Wayland through appropriate PipeWire/desktop portal interfaces and X11 through supported desktop capture interfaces.
- Sample the selected display or game window where supported; respect capture permissions.
- Default to 5 FPS, configurable between 1 and 30 FPS.
- Crop to profile-defined regions of interest and avoid unnecessary full-resolution processing.
- Support relative screen coordinates, resolution changes and HUD scaling.
- Pause or reduce sampling when detection is disabled or the game is not active, where reliable identification is available.

The target distribution, compositor and capture permissions remain to be confirmed.

## 6. Recognition engine

Use OpenCV template matching as the initial method. Add Tesseract OCR when needed to confirm text or distinguish similar events. Machine learning is optional and outside the MVP.

Profiles shall define reference images, regions of interest, confidence thresholds, optional OCR patterns and confirmation rules. Actual Fortnite notification text and visual layouts must be validated from representative screenshots and recordings rather than assumed.

Support multiple-frame confirmation, confidence reporting, duplicate suppression and rejection of menu, spectator and unrelated HUD notifications. Game mode recognition is required where necessary to distinguish Reload victories from standard victories.

## 7. Event classification and correlation

Each event shall include a unique identifier, game/profile identifier, event type, detection timestamp, confidence, recognition method and requested recording policy. Include game mode when reliably known.

The correlation engine shall:

- Debounce persistent notifications and prevent repeated triggers.
- Group related eliminations within a configurable time window.
- Extend pending save deadlines when additional related events occur, subject to buffer capacity.
- Allow higher-priority events to supersede lower-priority pending events.
- Support separate or merged clips for overlapping events.
- Preserve individual event metadata and enforce configurable cooldowns.

Use a monotonic clock for scheduling and wall-clock timestamps for filenames and logs. A clip already saved cannot be retroactively extended; subsequent saves or optional post-processing may be needed.

## 8. GPU Screen Recorder integration

Implement a replay-trigger adapter with the following preference order:

1. Native IPC, if supported by the installed version and recording mode.
2. SIGUSR1 to the verified replay recorder process, if supported.
3. Existing shortcut through a supported desktop automation interface, only if explicitly configured and permitted by the compositor.

Example signal command for a controlled manual test:

```bash
pkill -USR1 -x gpu-screen-recorder
```

This command targets all matching processes. Before testing, verify that only the intended replay recorder is running and that its version supports this signal. The application should target a verified process ID rather than indiscriminately signalling all matching processes.

The adapter shall expose recorder availability, request replay saves, report errors and return a saved file path where supported. Do not treat successful signal delivery as proof that a file was saved. Preserve the existing manual shortcut. If the recorder is unavailable, log the failure and avoid silently starting a new recording session.

IPC commands, variable-duration saves and file-path responses must be validated against the installed recorder. No recorder configuration changes are required for the MVP.

## 9. Game profiles

Use external JSON configuration and reference images. New games should normally be supported without modifying core application logic.

Example illustrative profile:

```json
{
  "game": "Fortnite",
  "sample_fps": 5,
  "events": [
    {
      "id": "victory_royale",
      "enabled": true,
      "templates": ["templates/victory_royale/banner.png"],
      "confidence_threshold": 0.95,
      "pre_event_seconds": 45,
      "post_event_seconds": 10,
      "priority": 100
    }
  ]
}
```

The template path and threshold are illustrative. Profiles must also support normalised screen regions, OCR settings, game modes, cooldowns and event correlation rules. Future profiles may include Tekken 8, Street Fighter 6, Rocket League and Quake Live.

## 10. Clip management (optional after MVP)

GPU Screen Recorder remains responsible for creating video files in its existing output directory. OpenHighlights may associate confirmed output paths with detected events, store metadata in SQLite and optionally rename completed files.

Example filename: `2026-12-14_18-35-42_Fortnite_Victory-Royale.mp4`.

Do not rename files still being written, overwrite existing clips, or accidentally classify manual recordings. Where IPC does not return a path, filesystem monitoring may be used only when association is unambiguous. Leave ambiguous files unchanged. Automatic deletion is disabled by default.

## 11. Diagnostics and desktop interface

Detection-only mode is a first-class feature: recognise and log events without requesting any replay saves. Provide confidence scores, timestamps, screen-region previews and trigger results.

Example diagnostic output (illustrative):

```text
[18:21:04] Elimination detected       Confidence: 97%
[18:21:08] Double elimination        Confidence: 94%
[18:21:12] Triple elimination        Confidence: 96%
[18:21:17] Replay save requested
[18:35:42] Victory Royale detected    Confidence: 99%
[18:35:52] Replay save requested
```

A later lightweight Qt interface should provide active profile, recorder availability, detection status, last event, event toggles, clip timing, diagnostic preview and optional clip library. Support tray operation where available, pause/resume and optional desktop notifications. Recording quality controls remain in GPU Screen Recorder.

## 12. Proposed technology stack

| Component | Technology |
|---|---|
| Core application | Python 3 |
| Recognition | OpenCV |
| Optional OCR | Tesseract |
| Screen sampling | PipeWire / X11 |
| Replay recording | Existing GPU Screen Recorder |
| Configuration | JSON |
| Optional metadata | SQLite |
| Future GUI | PySide6 / Qt 6 |
| Testing | pytest |
| Source control | Git |
| Packaging | Native packages or Flatpak, subject to IPC/capture compatibility |

## 13. Proposed repository structure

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
│       └── templates/
│           ├── elimination/
│           ├── double_elimination/
│           ├── triple_elimination/
│           ├── victory_royale/
│           ├── reload_victory/
│           └── defeat/
├── tests/
│   ├── screenshots/
│   └── recordings/
├── spec.md
└── README.md
```

## 14. Performance and security

Initial engineering targets, subject to benchmarking: less than 3% incremental gaming FPS reduction relative to GPU Screen Recorder alone, less than 500 ms recognition latency (excluding deliberate confirmation and post-event delays), less than 5% CPU utilisation on reference hardware and less than 300 MB application memory excluding the recorder.

Use only normally visible desktop information. No game memory access, injection, game executable modifications, network interception, internal game hooks, anti-cheat interference or simulated gameplay inputs. Do not bypass desktop capture permissions. Compatibility with the user's current Fortnite/EAC environment must be tested; no official anti-cheat approval is claimed.

## 15. Testing and acceptance criteria

Use labelled screenshots and recorded gameplay for repeatable offline tests, including positive events, menus, spectator mode and ordinary gameplay. Test multiple resolutions, HUD scales and game modes. Mock recorder responses for unit tests and test failure handling, duplicate suppression and event scheduling.

Proposed acceptance targets: at least 95% event recall on a representative labelled dataset, fewer than one false replay trigger per hour of ordinary gameplay, no unintended duplicate clips and no disruption to manual replay saving. Benchmark with the existing recorder running as the baseline. Verify actual output timing and audio/video integrity in live tests.

## 16. Development roadmap

### Phase 1 — Recorder integration and proof of concept

- [ ] Verify installed GPU Screen Recorder version and replay mode.
- [ ] Validate an external replay-save command alongside the existing shortcut.
- [ ] Capture individual desktop frames.
- [ ] Collect and label Fortnite Victory Royale reference images.
- [ ] Implement detection-only mode and template matching.
- [ ] Automatically request a replay save after a confirmed Victory Royale.
- [ ] Prevent repeated saves for a persistent banner.
- [ ] Confirm output file creation and benchmark performance.

### Phase 2 — Fortnite event recognition

- [ ] Detect single, double and triple eliminations.
- [ ] Detect Reload victories and player defeats.
- [ ] Implement event correlation, cooldowns and configurable post-event delays.
- [ ] Validate recognition across HUD layouts and game modes.

### Phase 3 — Clip management and desktop interface

- [ ] Add optional clip naming and metadata.
- [ ] Implement profile configuration and diagnostics GUI.
- [ ] Add tray operation and optional notifications.

### Phase 4 — Optimisation and release

- [ ] Validate Wayland and X11 support.
- [ ] Improve recognition accuracy and resource usage.
- [ ] Document recorder compatibility and packaging.
- [ ] Publish source and community profile documentation if desired.

## 17. MVP definition

The MVP runs on the user's AMD Linux machine, detects a Fortnite Victory Royale from visible desktop frames, requests a replay save using the already-running GPU Screen Recorder after a configurable delay, prevents duplicate triggers and leaves the existing manual shortcut and recorder configuration intact. It includes detection-only mode and useful logs. A GUI, custom encoding, clip renaming and variable-duration replay saves are not required.

## 18. Outstanding decisions

- Installed GPU Screen Recorder version, replay duration and supported trigger interface.
- Linux distribution, compositor and Wayland/X11 capture method.
- Reference screenshot dataset and reliable Fortnite game mode indicators.
- Whether to enable optional clip renaming and exact-duration post-processing.
- Final application name, licence and packaging format.

## 19. Technical references

- [GPU Screen Recorder source](https://git.dec05eba.com/gpu-screen-recorder/)
- [GPU Screen Recorder manual](https://man.archlinux.org/man/gpu-screen-recorder.1.en)
- [OpenCV template matching](https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html)
- [Tesseract OCR](https://tesseract-ocr.github.io/)
- [PipeWire](https://docs.pipewire.org/)
- [Qt for Python](https://doc.qt.io/qtforpython-6/)

These references are starting points; installed-version capabilities have not yet been verified.
