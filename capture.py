"""Desktop frame sampling (spec.md §5).

Provides the capture backends OpenHighlights samples frames from. The
recognition pipeline must never depend on a specific backend directly --
only on the `FrameSource` interface -- so capture methods can be swapped
without touching detector.py.

Status: not yet implemented. Per plan.md §1/§4, the X11 path is built and
tested first on this machine (confirmed X11/Cinnamon); the PipeWire/portal
path is stubbed behind the same interface for later Wayland support.
"""
from __future__ import annotations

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
    """Desktop/window frame grab via X11. Primary backend for this machine.

    TODO (plan.md §4 step 4): implement capture, honouring sample_fps and
    profile-defined regions of interest (crop before heavy processing).
    """

    def __init__(self, sample_fps: float) -> None:
        self.sample_fps = sample_fps

    def frames(self) -> Iterator[Frame]:
        raise NotImplementedError("X11 capture not yet implemented -- see plan.md Phase 1")


class PipeWireFrameSource:
    """Desktop/window frame grab via PipeWire + desktop portal (Wayland).

    TODO (plan.md §7 Phase 4): implement once the X11 path is validated.
    Deferred intentionally -- do not block MVP on this.
    """

    def __init__(self, sample_fps: float) -> None:
        self.sample_fps = sample_fps

    def frames(self) -> Iterator[Frame]:
        raise NotImplementedError("PipeWire capture is a Phase 4 item -- see plan.md §7")
