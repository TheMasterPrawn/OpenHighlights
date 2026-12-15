"""Clip discovery and trimming (spec.md §10).

GPU Screen Recorder remains solely responsible for writing video files.
This module only ever locates a file GSR already finished writing and
produces a *new*, separate trimmed copy next to it -- never renames or
modifies GSR's own output, never overwrites an existing file, and leaves
ambiguous filesystem-monitoring matches unchanged (returns None rather
than guessing).

Without IPC (trigger.py's module docstring), SIGUSR1 always saves the
*entire* configured replay buffer, not a precise pre/post-event window --
so main.py delays the trigger signal by the event's post_event_seconds
after detection (letting the buffer accumulate that much real post-roll
before saving), which means the desired clip is always exactly the last
(pre_event_seconds + post_event_seconds) seconds of whatever GSR saves.
That's what trim_clip keeps, via a lossless ffmpeg stream copy.
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from capture import GSR_CONFIG_PATH


@dataclass(frozen=True)
class ClipRecord:
    event_uid: str
    source_path: str
    renamed_path: str | None = None


def associate_output(event_uid: str, saved_path: str) -> ClipRecord:
    """Link a trigger adapter's reported saved path to its triggering event.

    TODO (plan.md §6 step 1): store in SQLite. Not needed yet -- only
    find_newest_clip/trim_clip below are wired into main.py so far.
    """
    raise NotImplementedError("clip event-association is a Phase 3 item -- see plan.md §6")


def resolve_clip_directory(game: str, config_path: Path = GSR_CONFIG_PATH) -> Path:
    """Read GSR's own config for where it saves replay clips.

    Confirmed on this machine: `replay.organize_into_folders` is
    "yes_only_games", which puts clips in `<save_directory>/<Game>/`
    (title-cased, e.g. "Fortnite") rather than directly in
    `save_directory`. Falls back to `~/Videos/<Game>` if the config can't
    be read at all.
    """
    try:
        data = json.loads(config_path.read_text())
        replay = data.get("replay", {})
        save_directory = Path(replay.get("save_directory", str(Path.home() / "Videos")))
        organize = replay.get("organize_into_folders", "no")
    except (OSError, json.JSONDecodeError):
        save_directory = Path.home() / "Videos"
        organize = "yes_only_games"
    if organize.startswith("yes"):
        return save_directory / game.title()
    return save_directory


def find_newest_clip(
    directory: Path, known_before: set[Path], timeout: float = 15.0, poll_interval: float = 0.5
) -> Path | None:
    """Poll `directory` for a video file that wasn't in `known_before`.

    Callers should snapshot `set(directory.glob('*.mp4'))` *before*
    requesting the replay save, so a file that was already there (e.g.
    from a previous event) is never mistaken for this one -- an ambiguous
    match is exactly the case spec.md §10 says to leave alone, not guess.
    Returns None on timeout (e.g. the signal didn't actually produce a
    file -- trigger.py's module docstring: signal delivery is not proof
    of a save).
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if directory.exists():
            candidates = [p for p in directory.glob("*.mp4") if p not in known_before]
            if candidates:
                return max(candidates, key=lambda p: p.stat().st_mtime)
        time.sleep(poll_interval)
    return None


def wait_until_stable(path: Path, checks: int = 3, interval: float = 1.0) -> bool:
    """Block until `path`'s size hasn't changed across `checks` consecutive
    polls, so a trim never runs against a file GSR is still writing.
    Returns False if the file disappeared mid-wait.
    """
    stable_count = 0
    last_size = -1
    while stable_count < checks:
        time.sleep(interval)
        if not path.exists():
            return False
        size = path.stat().st_size
        stable_count = stable_count + 1 if size == last_size else 0
        last_size = size
    return True


def trim_clip(source: Path, keep_seconds: float, dest: Path) -> None:
    """Losslessly trim `source` to its last `keep_seconds` via stream copy.

    Never overwrites `source` or an existing `dest` -- raises instead of
    silently clobbering a clip (spec.md §10).
    """
    if dest.exists():
        raise FileExistsError(f"Refusing to overwrite existing clip: {dest}")
    subprocess.run(
        [
            "ffmpeg", "-y", "-sseof", f"-{keep_seconds}",
            "-i", str(source),
            "-c", "copy", str(dest),
        ],
        check=True,
        capture_output=True,
    )
