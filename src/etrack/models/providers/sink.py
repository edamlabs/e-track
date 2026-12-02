"""models/providers/sink: what a sink and its watchers exchange — a batch item, a kept frame, a refusal, a thread listed."""

from datetime import datetime

import msgspec

from etrack.models.shared.event import RunEvent
from etrack.models.shared.payload import Payload

### What an event becomes in a batch: a value msgspec encodes — a struct, a mapping, or the stored bytes (`Raw`).
type Item = msgspec.Struct | Payload | msgspec.Raw


class LiveFrame(msgspec.Struct, frozen=True, kw_only=True):
    """A frame as a watcher receives it: its place in the thread, and the event."""

    offset: int
    event: RunEvent


class Refusal(msgspec.Struct, frozen=True, kw_only=True):
    """Why a remote system did not take what it was sent: the status (0 when the network failed), the reason in its own
    words, and whether trying again could change it (`final`: never)."""

    status: int
    reason: str
    final: bool


class LiveSummary(msgspec.Struct, frozen=True, kw_only=True):
    """A kept thread as a picker lists it: its next offset, its runs in the order they began, its last frame's time."""

    thread: str
    offset: int
    runs: tuple[str, ...]
    last: datetime
