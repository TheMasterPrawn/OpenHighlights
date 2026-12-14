"""Replay-trigger adapter for GPU Screen Recorder (spec.md §8).

Preference order per spec: native IPC > SIGUSR1 to a verified process >
existing shortcut via desktop automation, only if explicitly configured.
Successful signal delivery is NOT proof that a file was saved -- callers
must treat `request_replay_save()` as "best effort requested", not
confirmed.

Verified against the live process tree and the installed man page on
2026-12-14 (plan.md §1/§4 step 1):

- Flatpak sandboxing is NOT the blocker the spec worried about -- gsr-ui and
  the real `gpu-screen-recorder` binary it spawns are ordinary, unsandboxed
  (PID-namespace-wise) processes on this machine's `ps -ef`.
- The spec's illustrative `pkill -USR1 -x gpu-screen-recorder` can never
  match anything: Linux truncates `/proc/<pid>/comm` to 15 bytes, and
  "gpu-screen-recorder" is 19/20 chars, so `-x` (exact comm match) silently
  never matches. Confirmed live with `pgrep -x`.
- The installed man page's own documented command uses `-f` (full cmdline,
  not comm) instead: `pkill -SIGUSR1 -f "^gpu-screen-recorder"`.
- `-f` alone is still not safe to use directly: the same binary is invoked
  transiently for `--info`, `--list-capture-options`, and screenshots
  (confirmed in audiodongles/gsr_launch.log), all of which also start with
  `gpu-screen-recorder`. Only the actual replay-buffer invocation carries
  `-replay-storage` in its arguments -- that's the reliable discriminator
  used below to resolve a single PID before ever signalling.
- Native IPC (`-ipc <socket_path>`) exists in the installed version
  (6.2.3) and would be strictly better (arbitrary-duration saves, reports
  the saved path), but the bundled GUI never passes `-ipc` when it launches
  the recorder (no such key anywhere in config_ui) -- not usable against
  the user's actual setup without a GUI change upstream. Not implemented
  here; SignalTriggerAdapter is the adapter actually usable today.

Confirmed live 2026-12-14 during an actual Fortnite Blitz match: PID
resolution found exactly one candidate, SIGUSR1 delivered in 13ms, and a
valid ~46.5s clip appeared in ~/Videos/Fortnite/ within seconds (buffer
was 45s at the time). The user has since confirmed the existing manual
save hotkey still works fine alongside this signal path -- no conflict.

Also unrelated to this adapter but load-bearing: the configured replay
buffer (`config_ui` -> `replay.time`) was 15 seconds at initial
verification, then raised to 60s by the user (2026-12-14), meeting
spec.md §4's largest total-window requirement (55s, Victory
Royale/Reload Victory: post-event seconds are captured by delaying the
save call, not by the recorder continuing past it, so the buffer must
cover pre+post, not just pre). No trigger mechanism can recover footage
the buffer never retained -- that's a GSR settings change, not something
this adapter can work around. Also note: without IPC, SIGUSR1 always
saves the *entire* buffer as one file -- a precise "last 15-20 seconds"
clip needs a post-save trim step (clip_manager.py, Phase 3), not a
shorter buffer.
"""
from __future__ import annotations

import os
import signal
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

RECORDER_CMD_PREFIX = "gpu-screen-recorder"
REPLAY_MODE_MARKER = "-replay-storage"


@dataclass(frozen=True)
class TriggerResult:
    requested: bool
    error: str | None = None
    saved_path: str | None = None


class TriggerAdapter(Protocol):
    def is_recorder_available(self) -> bool:
        ...

    def request_replay_save(self) -> TriggerResult:
        ...


def find_replay_recorder_pid() -> int | None:
    """Resolve the single PID actually running GSR's replay buffer.

    Returns None if no match or more than one match is found -- callers
    must never signal when the result is ambiguous (spec §8: "target a
    verified process ID rather than indiscriminately signalling all
    matching processes").
    """
    candidates: list[int] = []
    for proc_dir in Path("/proc").glob("[0-9]*"):
        cmdline_path = proc_dir / "cmdline"
        try:
            raw = cmdline_path.read_bytes()
        except (OSError, PermissionError):
            continue
        if not raw:
            continue
        args = raw.decode(errors="replace").split("\0")
        if not args or not args[0].endswith(RECORDER_CMD_PREFIX):
            continue
        if REPLAY_MODE_MARKER not in args:
            continue
        candidates.append(int(proc_dir.name))

    if len(candidates) != 1:
        return None
    return candidates[0]


class SignalTriggerAdapter:
    """SIGUSR1-based adapter, targeting a single verified PID only.

    Never does a blind `pkill`/pattern-match signal -- resolves the replay
    recorder's PID via find_replay_recorder_pid() first, and refuses to act
    if that resolution is ambiguous (zero or multiple candidates).
    """

    def is_recorder_available(self) -> bool:
        return find_replay_recorder_pid() is not None

    def request_replay_save(self) -> TriggerResult:
        pid = find_replay_recorder_pid()
        if pid is None:
            return TriggerResult(requested=False, error="no single verified replay recorder process found")
        try:
            os.kill(pid, signal.SIGUSR1)
        except ProcessLookupError:
            return TriggerResult(requested=False, error=f"process {pid} exited before signal delivery")
        except PermissionError:
            return TriggerResult(requested=False, error=f"not permitted to signal process {pid}")
        # Signal delivery is not proof a file was saved -- see module docstring.
        return TriggerResult(requested=True, saved_path=None)
