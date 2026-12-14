"""Replay-trigger adapter for GPU Screen Recorder (spec.md §8).

Preference order per spec: native IPC > SIGUSR1 to a verified process >
existing shortcut via desktop automation, only if explicitly configured.
Successful signal delivery is NOT proof that a file was saved -- callers
must treat `request_replay_save()` as "best effort requested", not
confirmed.

Status: not yet implemented. plan.md §4 step 1 flags the open risk here --
GPU Screen Recorder on this machine runs under Flatpak (confirmed in
audiodongles/gpu-screen-recorder-ps-link-audio-fix.md), which sandboxes the
process under bwrap. Whether SIGUSR1 reaches the real recorder process
through that sandbox, or whether the existing manual shortcut uses a
different mechanism (desktop portal global shortcut, D-Bus) that should be
reused instead, must be verified against the live process tree before any
of this is implemented -- do not assume the spec's illustrative
`pkill -USR1 -x gpu-screen-recorder` works as-is.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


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


class SignalTriggerAdapter:
    """SIGUSR1-based adapter, targeting a verified PID only.

    TODO (plan.md §4 step 1): resolve the Flatpak/signal question first.
    Must never do a blind `pkill` by name -- resolve and pin a specific,
    verified PID before signalling.
    """

    def __init__(self, process_name: str = "gpu-screen-recorder") -> None:
        self.process_name = process_name

    def is_recorder_available(self) -> bool:
        raise NotImplementedError("see plan.md §4 step 1 -- verify process tree first")

    def request_replay_save(self) -> TriggerResult:
        raise NotImplementedError("see plan.md §4 step 1 -- verify process tree first")
