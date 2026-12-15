"""Recognition engine and game profile loading (spec.md §6, §9).

OCR is the primary recognition method (plan.md §1: clipmaker already proves
OCR-only keyword matching works for Fortnite on this machine, with no
template images at all). Template matching is kept as an optional cheap
pre-filter, not a prerequisite.

Status: profile loading mirrors clipmaker/clipmaker/config.py (a proven
pattern). detect_in_frame (plan.md §4 step 6) is now implemented, ported
from clipmaker/clipmaker/detector.py's ocr_all_regions/detect_in_sample
split -- one OCR pass per frame over the regions actually referenced by an
enabled event (plus any 'secondary' regions, which are diagnostic-only and
never produce a hit), then keyword matching against that single pass.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np

from events import DetectionHit
from ocr import OcrEngine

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
class PreFilter:
    """Cheap OpenCV template-match gate in front of a region's OCR call.

    Added 2026-12-15: a continuous per-sample EasyOCR call visibly
    stuttered the game even at 1fps -- each call needs ~200ms of GPU time
    regardless of how often it runs, which is long enough on its own to be
    perceptible. This gates OCR behind a near-free (<1ms, CPU-only)
    template match against a fixed-position HUD element (e.g. the
    elimination banner's skull icon) within the region's own crop, so the
    expensive call only fires when a banner is actually plausibly present.

    A region can have more than one PreFilter (Region.pre_filters) --
    added the same day once elimination_banner turned out to show three
    visually distinct icon clusters (1/2/3 skulls, for elimination/
    double/triple elim) at the same screen position. The single-skull
    template scored 0.16-0.42 against real double/triple frames, well
    below the 0.5 threshold tuned for solo eliminations -- one template
    per variant, OR-combined (pass if ANY scores above ITS OWN
    threshold), instead of trying to force one template to cover all
    three.
    """

    template: np.ndarray
    bbox_pct: BoxPct  # relative to the region's own crop, not the full frame
    threshold: float


@dataclass(frozen=True)
class Region:
    name: str
    box_pct: BoxPct
    upscale: float = 1.0
    preprocess: tuple[str, ...] = ()
    role: str = "primary"
    pre_filters: tuple[PreFilter, ...] = ()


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


def _load_pre_filter(profile_dir: Path, data: dict) -> PreFilter:
    template_path = profile_dir / data["template"]
    template = cv2.imread(str(template_path))
    if template is None:
        raise ValueError(f"Could not load pre_filter template image: {template_path}")
    return PreFilter(
        template=template,
        bbox_pct=BoxPct(**data["bbox_pct"]),
        threshold=data.get("threshold", 0.5),
    )


def _load_pre_filters(profile_dir: Path, r: dict) -> tuple[PreFilter, ...]:
    if "pre_filters" in r:
        return tuple(_load_pre_filter(profile_dir, pf) for pf in r["pre_filters"])
    if "pre_filter" in r:  # singular form, one filter
        return (_load_pre_filter(profile_dir, r["pre_filter"]),)
    return ()


def load_profile(path: str | Path) -> GameProfile:
    path = Path(path)
    data = json.loads(path.read_text())

    regions = tuple(
        Region(
            name=r["name"],
            box_pct=BoxPct(**r["box_pct"]),
            upscale=r.get("upscale", 1.0),
            preprocess=tuple(r.get("preprocess", ())),
            role=r.get("role", "primary"),
            pre_filters=_load_pre_filters(path.parent, r),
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


def restrict_to_events(profile: GameProfile, event_ids: tuple[str, ...]) -> GameProfile:
    """Return a copy of profile with only the given events kept.

    Lets a caller (e.g. main.py's --only-events) cut OCR cost down to
    exactly the regions those events need for a focused test run --
    plan.md §4 step 5's "eliminations before Victory Royale" testing order
    is exactly this kind of narrowing -- without editing the profile file.
    """
    wanted = set(event_ids)
    events = tuple(e for e in profile.events if e.id in wanted)
    missing = wanted - {e.id for e in events}
    if missing:
        raise ValueError(f"Unknown event id(s) {missing} in profile {profile.game!r}")
    return replace(profile, events=events)


def _crop_region(image: np.ndarray, region: Region) -> np.ndarray:
    h, w = image.shape[:2]
    x0, y0, x1, y1 = region.box_pct.to_pixels(w, h)
    return image[y0:y1, x0:x1]


def _passes_pre_filter(crop: np.ndarray, region: Region) -> bool:
    """True if region's OCR call should run for this frame.

    No pre_filters configured -> always run (no gating). Otherwise OR-
    combined: passes if ANY configured filter scores above its own
    threshold (see PreFilter's docstring for why a region can have more
    than one). Fails OPEN (returns True) on any single filter's sizing
    problem -- e.g. its bbox no longer fits the crop because of a
    resolution change -- rather than silently going blind to every event
    using this region. The gate is a performance optimisation, not a
    correctness requirement; letting OCR run unnecessarily is the safe
    failure mode, missing a real event is not.
    """
    if not region.pre_filters:
        return True
    h, w = crop.shape[:2]
    for pre_filter in region.pre_filters:
        x0, y0, x1, y1 = pre_filter.bbox_pct.to_pixels(w, h)
        patch = crop[y0:y1, x0:x1]
        if (
            patch.size == 0
            or patch.shape[0] < pre_filter.template.shape[0]
            or patch.shape[1] < pre_filter.template.shape[1]
        ):
            return True
        result = cv2.matchTemplate(patch, pre_filter.template, cv2.TM_CCOEFF_NORMED)
        if result.max() >= pre_filter.threshold:
            return True
    return False


def ocr_all_regions(
    image: np.ndarray,
    profile: GameProfile,
    ocr: OcrEngine,
    include_secondary: bool = False,
    suppress: frozenset[str] = frozenset(),
) -> dict[str, list[tuple[str, float]]]:
    """Run OCR once per region this frame actually needs.

    "Needs" = referenced by an enabled event's `regions`, plus -- only when
    `include_secondary` is set -- regions flagged `role: "secondary"` in the
    profile (diagnostic-only regions like `killfeed`, which can never
    produce a hit in detect_in_frame; worth the extra OCR cost during a
    --verbose tuning session, not during a plain detect-only run where
    nothing is reading them). Regions that are neither get skipped
    entirely either way (e.g. `elimination_toast`, documented as
    superseded/unreliable).

    A region with a `pre_filter` configured additionally gets a cheap
    template-match gate before OCR runs at all -- see PreFilter's
    docstring for why this exists.

    `suppress` names regions to skip entirely regardless of the gate --
    a caller-maintained cooldown (plan.md §4 step 8's debounce, pulled
    forward from a later step): live testing showed a real banner stays
    on screen for ~1s, long enough for ~5 back-to-back frames at 5fps to
    each independently pass the gate and run a full OCR call, stacking
    into one multi-second GPU burst and a visible frame-rate drop right
    at the kill moment. Once a region produces a hit, the caller should
    suppress it for profile.grouping.cooldown_seconds so that one real
    event costs one OCR call, not five.
    """
    needed = {name for e in profile.events if e.enabled for name in e.regions}
    if include_secondary:
        needed |= {r.name for r in profile.regions if r.role == "secondary"}

    region_texts: dict[str, list[tuple[str, float]]] = {}
    for region in profile.regions:
        if region.name not in needed:
            continue
        if region.name in suppress:
            region_texts[region.name] = []
            continue
        crop = _crop_region(image, region)
        if not _passes_pre_filter(crop, region):
            region_texts[region.name] = []
            continue
        region_texts[region.name] = ocr.read_region(crop, region.preprocess, region.upscale)
    return region_texts


def hits_from_region_texts(
    region_texts: dict[str, list[tuple[str, float]]],
    profile: GameProfile,
    time_monotonic: float,
) -> list[DetectionHit]:
    """Match each enabled event's keywords against an already-OCR'd pass.

    Split out from detect_in_frame so a caller that also wants the raw
    region text (e.g. a --verbose tuning dump) can reuse one OCR pass for
    both, instead of paying for OCR twice per frame.
    """
    hits: list[DetectionHit] = []
    for event in profile.events:
        if not event.enabled:
            continue
        for region_name in event.regions:
            for text, confidence in region_texts.get(region_name, ()):
                if confidence < event.confidence_threshold:
                    continue
                upper = text.upper()
                if any(kw.upper() in upper for kw in event.keywords_any):
                    hits.append(
                        DetectionHit(
                            event_id=event.id,
                            label=event.label,
                            confidence=confidence,
                            time_monotonic=time_monotonic,
                            region=region_name,
                            priority=event.priority,
                        )
                    )
    return hits


def detect_in_frame(
    image: np.ndarray, profile: GameProfile, ocr: OcrEngine, time_monotonic: float
) -> list[DetectionHit]:
    """Convenience wrapper: one OCR pass over the needed regions, then
    keyword matching. See ocr_all_regions/hits_from_region_texts above if
    the raw per-region OCR text is also needed (avoids a second OCR pass).
    """
    region_texts = ocr_all_regions(image, profile, ocr)
    return hits_from_region_texts(region_texts, profile, time_monotonic)
