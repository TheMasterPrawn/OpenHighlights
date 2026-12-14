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

import time
from dataclasses import dataclass
from typing import Iterator, Protocol

import numpy as np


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
    (virtual screen), 1 = first physical monitor, 2 = second, etc. Default
    of 1 is a guess at "the monitor you actually play on" -- not yet
    cross-checked against which output GSR itself is recording
    (`-w DisplayPort-0` in the verified launch command, plan.md §1).
    TODO: match monitor_index to that output automatically instead of
    assuming index 1 is correct when more than one monitor is connected.
    """

    def __init__(self, sample_fps: float, monitor_index: int = 1) -> None:
        self.sample_fps = sample_fps
        self.monitor_index = monitor_index

    def frames(self) -> Iterator[Frame]:
        import mss

        interval = 1.0 / self.sample_fps
        with mss.mss() as sct:
            monitor = sct.monitors[self.monitor_index]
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
