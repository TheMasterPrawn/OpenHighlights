"""OpenHighlights CLI entry point (spec.md §11, plan.md §4/§11).

Headless by design -- detection-only mode and live triggering must both
work without Qt installed (ui/app.py is a separate, optional entry point).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

import clip_manager
from capture import X11FrameSource
from detector import PROFILES_DIR, hits_from_region_texts, load_profile, ocr_all_regions, restrict_to_events
from ocr import OcrEngine
from trigger import SignalTriggerAdapter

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

    events_by_id = {e.id: e for e in profile.events}

    trigger = None
    clip_dir = None
    if not args.detect_only:
        trigger = SignalTriggerAdapter()
        if not trigger.is_recorder_available():
            print(
                "No single verified GPU Screen Recorder replay process found -- "
                "start replay recording first (plan.md §1/§4 step 1), or pass --detect-only.",
                file=sys.stderr,
            )
            return 2
        clip_dir = clip_manager.resolve_clip_directory(profile.game)

    sample_fps = args.sample_fps or profile.sample_fps
    source = X11FrameSource(sample_fps=sample_fps)
    ocr = OcrEngine()

    mode = "detect-only" if trigger is None else "LIVE (will request real replay saves)"
    print(
        f"OpenHighlights {mode} -- game={profile.game} sample_fps={sample_fps} "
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
                if trigger is not None:
                    event_def = events_by_id[hit.event_id]
                    known_before = set(clip_dir.glob("*.mp4")) if clip_dir.exists() else set()
                    # Delay the signal so the replay buffer actually
                    # accumulates post_event_seconds of real post-roll
                    # before GSR saves it -- see clip_manager.py's module
                    # docstring for why this makes the desired clip always
                    # exactly the last (pre+post) seconds of the save.
                    time.sleep(event_def.post_event_seconds)
                    # Signal delivery is not proof a file was saved -- see
                    # trigger.py's module docstring. Never assume otherwise.
                    result = trigger.request_replay_save()
                    if not result.requested:
                        print(f"    -> replay save NOT requested: {result.error}", file=sys.stderr)
                        continue
                    print(f"    -> replay save requested")
                    newest = clip_manager.find_newest_clip(clip_dir, known_before)
                    if newest is None:
                        print(f"    -> no new clip appeared in {clip_dir} within timeout", file=sys.stderr)
                        continue
                    if not clip_manager.wait_until_stable(newest):
                        print(f"    -> {newest} disappeared before it finished writing", file=sys.stderr)
                        continue
                    keep_seconds = event_def.pre_event_seconds + event_def.post_event_seconds
                    dest = newest.with_name(f"{newest.stem}_clip{newest.suffix}")
                    try:
                        clip_manager.trim_clip(newest, keep_seconds, dest)
                        print(f"    -> trimmed {keep_seconds:.0f}s clip saved to {dest}")
                    except (subprocess.CalledProcessError, FileExistsError) as exc:
                        print(f"    -> trim failed: {exc}", file=sys.stderr)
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
