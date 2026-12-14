"""Optional clip metadata and naming (spec.md §10). Phase 3 item.

GPU Screen Recorder remains solely responsible for writing video files.
This module only ever associates confirmed output paths with detected
events and optionally renames completed files -- never renames a file
still being written, never overwrites an existing clip, and leaves
ambiguous filesystem-monitoring matches unchanged. Automatic deletion is
disabled by default.

Status: not yet implemented -- see plan.md §6 (Phase 3).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClipRecord:
    event_uid: str
    source_path: str
    renamed_path: str | None = None


def associate_output(event_uid: str, saved_path: str) -> ClipRecord:
    """Link a trigger adapter's reported saved path to its triggering event.

    TODO (plan.md §6 step 1): store in SQLite; guard against ambiguous
    filesystem-monitoring matches when IPC doesn't return a path directly.
    """
    raise NotImplementedError("clip management is a Phase 3 item -- see plan.md §6")
