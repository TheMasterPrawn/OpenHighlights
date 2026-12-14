"""Event classification and correlation (spec.md §7).

Turns raw per-frame detector hits into confirmed, deduplicated events with
scheduling metadata for the trigger adapter. Must use a monotonic clock for
scheduling and wall-clock timestamps only for filenames/logs.

Status: not yet implemented -- see plan.md §4 step 8 (debounce) and §5
(full correlation engine: grouping window, deadline extension, priority
supersession, cooldowns).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DetectionHit:
    event_id: str
    label: str
    confidence: float
    time_monotonic: float
    region: str
    priority: int


@dataclass(frozen=True)
class ConfirmedEvent:
    uid: str
    event_id: str
    label: str
    confidence: float
    detected_at_monotonic: float
    priority: int
    game_mode: str | None = None


def new_event_uid() -> str:
    return str(uuid.uuid4())


def debounce(hits: list[DetectionHit], cooldown_seconds: float) -> list[DetectionHit]:
    """Collapse repeated hits for the same persistent banner into one.

    TODO (plan.md §4 step 8): implement for the MVP's single-event case
    (Victory Royale) before generalising to the full correlation engine
    below.
    """
    raise NotImplementedError("debounce not yet implemented -- see plan.md Phase 1")


def correlate(hits: list[DetectionHit], max_gap_seconds: float) -> list[ConfirmedEvent]:
    """Group related hits, apply priority supersession and cooldowns.

    TODO (plan.md §5 step 3): debounce, grouping window, pending-deadline
    extension subject to buffer capacity, priority supersession, separate
    vs. merged clips for overlapping events.
    """
    raise NotImplementedError("event correlation is a Phase 2 item -- see plan.md §5")
