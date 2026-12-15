"""Desktop frame sampling (spec.md §5).

Provides the capture backends OpenHighlights samples frames from. The
recognition pipeline must never depend on a specific backend directly --
only on the `FrameSource` interface -- so capture methods can be swapped
without touching detector.py.

Status: X11FrameSource implemented (plan.md §4 step 4), using mss. The
PipeWire/portal path remains a stub behind the same interface, deferred to
Phase 4 (Wayland not needed on this X11/Cinnamon machine).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol

import numpy as np

GSR_CONFIG_PATH = Path.home() / ".var/app/com.dec05eba.gpu_screen_recorder/config/gpu-screen-recorder/config_ui"


def resolve_recorder_output(config_path: Path = GSR_CONFIG_PATH) -> str | None:
    """Read the xrandr output name (e.g. "DisplayPort-0") GSR's replay mode
    is configured to capture, straight from its own config_ui.

    Returns None if the config is missing or doesn't have this key (e.g. a
    machine that hasn't run/configured GSR yet) -- callers must fall back
    to a fixed default in that case, not raise.
    """
    try:
        data = json.loads(config_path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return data.get("replay", {}).get("record_options", {}).get("record_area_option")


def resolve_monitor_index(sct, target_output: str | None, fallback: int = 1) -> int:
    """Match mss's monitor list against GSR's configured capture output.

    mss >=10 annotates each physical monitor dict on Linux with an 'output'
    key holding its xrandr name -- confirmed live on this machine (mss
    10.2.0): index 1 is {'output': 'DisplayPort-0', ...}, index 2 is
    {'output': 'HDMI-A-0', ...}. Matching on that name is correct on any
    monitor layout; the old hardcoded default of 1 only happened to be
    right here because DisplayPort-0 is also mss's first physical monitor.
    """
    if target_output is None:
        return fallback
    for index, monitor in enumerate(sct.monitors):
        if monitor.get("output") == target_output:
            return index
    return fallback


@dataclass(frozen=True)
class Frame:
    timestamp_monotonic: float
    image: np.ndarray


class FrameSource(Protocol):
    def frames(self) -> Iterator[Frame]:
        """Yield sampled desktop frames at the configured sample_fps."""
        ...


class X11FrameSource:
    """Desktop/window frame grab via X11, using mss (XShm/XGetImage).

    Confirmed this machine is X11/Cinnamon (plan.md §1), so this is the
    primary backend -- no portal/PipeWire involvement needed or expected.

    Only grabs the full configured monitor; cropping to profile-defined
    regions of interest happens downstream in detector.py (spec.md §5 says
    to avoid unnecessary full-resolution *processing*, not full-resolution
    *capture* -- mss's X11 grab is already cheap, the OCR/template-matching
    cost it's protecting against happens after this).

    monitor_index follows mss's convention: 0 = all monitors combined
    (virtual screen), 1 = first physical monitor, 2 = second, etc. Leaving
    it as None (the default) auto-resolves against GSR's own configured
    replay capture output (`config_ui` -> `replay.record_options.
    record_area_option`, confirmed live as "DisplayPort-0") via
    `resolve_monitor_index`, instead of assuming a fixed index -- that
    assumption only happened to be right on this machine's current
    monitor layout. Pass an explicit index to override auto-resolution.
    """

    def __init__(self, sample_fps: float, monitor_index: int | None = None) -> None:
        self.sample_fps = sample_fps
        self.monitor_index = monitor_index

    def frames(self) -> Iterator[Frame]:
        import mss

        interval = 1.0 / self.sample_fps
        with mss.mss() as sct:
            index = self.monitor_index
            if index is None:
                index = resolve_monitor_index(sct, resolve_recorder_output())
            monitor = sct.monitors[index]
            next_due = time.monotonic()
            while True:
                now = time.monotonic()
                if now < next_due:
                    time.sleep(next_due - now)
                    now = time.monotonic()
                shot = sct.grab(monitor)
                # mss gives BGRA; drop the alpha channel to get OpenCV's
                # expected BGR layout.
                image = np.asarray(shot)[:, :, :3]
                yield Frame(timestamp_monotonic=now, image=image)

                next_due += interval
                # If a slow downstream consumer (OCR) left us more than one
                # interval behind, resync to "now" instead of bursting out
                # a string of back-to-back catch-up frames.
                if time.monotonic() - next_due > interval:
                    next_due = time.monotonic()


class PipeWireFrameSource:
    """Desktop/window frame grab via PipeWire + desktop portal (Wayland).

    TODO (plan.md §7 Phase 4): implement once the X11 path is validated.
    Deferred intentionally -- do not block MVP on this.
    """

    def __init__(self, sample_fps: float) -> None:
        self.sample_fps = sample_fps

    def frames(self) -> Iterator[Frame]:
        raise NotImplementedError("PipeWire capture is a Phase 4 item -- see plan.md §7")
