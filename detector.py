"""Recognition engine and game profile loading (spec.md §6, §9).

OCR is the primary recognition method (plan.md §1: clipmaker already proves
OCR-only keyword matching works for Fortnite on this machine, with no
template images at all). Template matching is kept as an optional cheap
pre-filter, not a prerequisite.

Status: profile loading below mirrors clipmaker/clipmaker/config.py (a
proven pattern) and can be used as-is. OCR matching itself is not yet
implemented -- see plan.md §4 step 6.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from events import DetectionHit

PROFILES_DIR = Path(__file__).resolve().parent / "profiles"


@dataclass(frozen=True)
class BoxPct:
    x0: float
    y0: float
    x1: float
    y1: float

    def to_pixels(self, frame_w: int, frame_h: int) -> tuple[int, int, int, int]:
        return (
            int(self.x0 * frame_w),
            int(self.y0 * frame_h),
            int(self.x1 * frame_w),
            int(self.y1 * frame_h),
        )


@dataclass(frozen=True)
class Region:
    name: str
    box_pct: BoxPct
    upscale: float = 1.0
    preprocess: tuple[str, ...] = ()
    role: str = "primary"


@dataclass(frozen=True)
class EventDef:
    id: str
    label: str
    enabled: bool
    keywords_any: tuple[str, ...]
    regions: tuple[str, ...]
    templates: tuple[str, ...]
    confidence_threshold: float
    pre_event_seconds: float
    post_event_seconds: float
    priority: int
    game_mode: str | None = None


@dataclass(frozen=True)
class GroupingConfig:
    max_gap_seconds: float
    cooldown_seconds: float


@dataclass(frozen=True)
class GameProfile:
    game: str
    sample_fps: float
    regions: tuple[Region, ...]
    events: tuple[EventDef, ...]
    grouping: GroupingConfig

    def region(self, name: str) -> Region:
        for r in self.regions:
            if r.name == name:
                return r
        raise KeyError(f"Unknown region {name!r} in profile {self.game!r}")


def load_profile(path: str | Path) -> GameProfile:
    data = json.loads(Path(path).read_text())

    regions = tuple(
        Region(
            name=r["name"],
            box_pct=BoxPct(**r["box_pct"]),
            upscale=r.get("upscale", 1.0),
            preprocess=tuple(r.get("preprocess", ())),
            role=r.get("role", "primary"),
        )
        for r in data["regions"]
    )
    region_names = {r.name for r in regions}

    events = tuple(
        EventDef(
            id=e["id"],
            label=e["label"],
            enabled=e.get("enabled", True),
            keywords_any=tuple(e.get("keywords_any", ())),
            regions=tuple(e["regions"]),
            templates=tuple(e.get("templates", ())),
            confidence_threshold=e.get("confidence_threshold", 0.9),
            pre_event_seconds=e["pre_event_seconds"],
            post_event_seconds=e["post_event_seconds"],
            priority=e.get("priority", 0),
            game_mode=e.get("game_mode"),
        )
        for e in data["events"]
    )
    for e in events:
        missing = set(e.regions) - region_names
        if missing:
            raise ValueError(f"Event {e.id!r} references unknown region(s) {missing}")

    return GameProfile(
        game=data["game"],
        sample_fps=data.get("sample_fps", 5),
        regions=regions,
        events=events,
        grouping=GroupingConfig(**data["grouping"]),
    )


def detect_in_frame(image: np.ndarray, profile: GameProfile) -> list[DetectionHit]:
    """Run OCR/template matching for each enabled event against its regions.

    TODO (plan.md §4 step 6): implement OCR matching against the ported
    banner_upper_center/banner_lower_center regions, reusing the EasyOCR
    approach proven in clipmaker/clipmaker/ocr.py.
    """
    raise NotImplementedError("detection not yet implemented -- see plan.md Phase 1")
