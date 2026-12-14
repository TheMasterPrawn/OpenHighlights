"""OpenHighlights CLI entry point (spec.md §11, plan.md §4/§11).

Headless by design -- detection-only mode and live triggering must both
work without Qt installed (ui/app.py is a separate, optional entry point).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from detector import PROFILES_DIR, load_profile

DEFAULT_SAMPLE_FPS = 5


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="openhighlights",
        description="Detect gameplay events from live desktop frames and request GPU Screen Recorder replay saves.",
    )
    p.add_argument("--game", default="fortnite", help="Game profile name (looks up profiles/<game>/profile.json)")
    p.add_argument("--profile", help="Explicit path to a game profile JSON, overrides --game")
    p.add_argument("--sample-fps", type=float, default=None, help="Override the profile's frame sampling rate")
    p.add_argument("--detect-only", action="store_true", help="Log detected events; never request a replay save")
    p.add_argument("--verbose", action="store_true", help="Print per-sample detection hits as they're found")
    return p


def resolve_profile_path(args: argparse.Namespace) -> Path:
    if args.profile:
        return Path(args.profile)
    return PROFILES_DIR / args.game / "profile.json"


def run(args: argparse.Namespace) -> int:
    profile_path = resolve_profile_path(args)
    if not profile_path.exists():
        print(f"Game profile not found: {profile_path}", file=sys.stderr)
        return 2
    load_profile(profile_path)  # fail fast on a malformed profile

    # TODO (plan.md §4): wire capture.py -> detector.py -> events.py ->
    # trigger.py here once each stage is implemented. Currently a no-op
    # beyond profile validation.
    print(
        "OpenHighlights pipeline not yet implemented -- profile loaded OK. "
        "See plan.md Phase 1 for the next steps.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
