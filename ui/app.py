"""PySide6 diagnostics window + tray entry point (spec.md §11, plan.md §11).

Separate from main.py deliberately: detection-only/background operation
must keep working without Qt installed.

Status: not yet implemented -- Phase 3 item. Planned scope (plan.md §11):
active profile, recorder/trigger-path availability, detection on/off, last
N events with confidence, a live region-of-interest preview, per-event
enable toggles and timing fields, tray icon with pause/resume/quit, and
optional desktop notifications. Explicitly out of scope: any GPU Screen
Recorder quality/codec/output-directory control -- status only, never
configuration.
"""
from __future__ import annotations


def main() -> int:
    raise NotImplementedError("UI not yet implemented -- see plan.md §11")


if __name__ == "__main__":
    raise SystemExit(main())
