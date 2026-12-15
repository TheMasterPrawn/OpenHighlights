"""OpenHighlights CLI entry point (spec.md §11, plan.md §4/§11).

Headless by design -- detection-only mode and live triggering must both
work without Qt installed (ui/app.py is a separate, optional entry point).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from capture import X11FrameSource
from detector import PROFILES_DIR, hits_from_region_texts, load_profile, ocr_all_regions, restrict_to_events
from ocr import OcrEngine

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
    p.add_argument(
        "--only-events",
        help="Comma-separated event ids to restrict detection to (cuts OCR cost to just their regions), "
        "e.g. --only-events elimination",
    )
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
    profile = load_profile(profile_path)  # fail fast on a malformed profile

    if args.only_events:
        profile = restrict_to_events(profile, tuple(args.only_events.split(",")))

    if not args.detect_only:
        # TODO (plan.md §4 step 7): wire a confirmed hit to trigger.py's
        # SignalTriggerAdapter, through events.py's debounce (step 8) once
        # that exists. Refuse to run live rather than silently no-op.
        print(
            "Live triggering isn't wired up yet (plan.md Phase 1 step 7) -- "
            "pass --detect-only.",
            file=sys.stderr,
        )
        return 2

    sample_fps = args.sample_fps or profile.sample_fps
    source = X11FrameSource(sample_fps=sample_fps)
    ocr = OcrEngine()

    print(
        f"OpenHighlights detect-only -- game={profile.game} sample_fps={sample_fps} "
        "(Ctrl+C to stop)",
        file=sys.stderr,
    )
    cooldown_until: dict[str, float] = {}
    try:
        for frame in source.frames():
            now = frame.timestamp_monotonic
            suppress = frozenset(region for region, until in cooldown_until.items() if now < until)
            region_texts = ocr_all_regions(
                frame.image, profile, ocr, include_secondary=args.verbose, suppress=suppress
            )
            hits = hits_from_region_texts(region_texts, profile, now)
            for hit in hits:
                cooldown_until[hit.region] = now + profile.grouping.cooldown_seconds
                stamp = time.strftime("%H:%M:%S")
                print(f"[{stamp}] {hit.label} detected  Confidence: {hit.confidence:.0%}  region={hit.region}")
            if args.verbose:
                for region_name, results in region_texts.items():
                    for text, confidence in results:
                        if text.strip():
                            print(f"    region={region_name} text={text!r} confidence={confidence:.2f}", file=sys.stderr)
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
