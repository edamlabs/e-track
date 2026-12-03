"""providers/adapters/sink/live/handle: LiveThread — one conversation kept in memory: its frames, its runs, who watches it.

The state is the thread's own: nothing outside reads a field, every change goes through a method."""

from collections import deque
from typing import TYPE_CHECKING

import anyio

from etrack.models.providers.sink import LiveFrame, LiveSummary

if TYPE_CHECKING:
    from datetime import datetime

    from anyio.streams.memory import MemoryObjectSendStream

    from etrack.models.shared.event import RunEvent


class LiveThread:
    """One conversation: its next offset, the last frames kept, its runs, when it last wrote, and who watches it."""

    __slots__ = ("_buffer", "_last", "_offset", "_runs", "_watchers")

    def __init__(self, buffer: int) -> None:
        self._buffer: deque[LiveFrame] = deque(maxlen=buffer)
        self._offset = 0
        self._runs: dict[str, None] = {}
        self._last: datetime | None = None
        self._watchers: set[MemoryObjectSendStream[LiveFrame]] = set()

    ##### PRIVATE #####

    @staticmethod
    def _keep_one(watcher: MemoryObjectSendStream[LiveFrame], frame: LiveFrame) -> bool:
        try:
            watcher.send_nowait(frame)
        except anyio.WouldBlock, anyio.BrokenResourceError, anyio.ClosedResourceError:
            return False
        return True

    ############################################################

    ##### PUBLIC #####

    @property
    def offset(self) -> int:
        """The offset the thread's next frame will take: how many frames it has had."""
        return self._offset

    def keep(self, event: RunEvent) -> None:
        """The event under the next offset, pushed to every watcher; a watcher that cannot take it is cut off."""
        frame = LiveFrame(offset=self._offset, event=event)
        self._offset += 1
        self._runs.setdefault(event.run_id)
        self._last = event.at
        self._buffer.append(frame)
        cut = [watcher for watcher in self._watchers if not self._keep_one(watcher, frame)]
        _ = [(self._watchers.discard(watcher), watcher.close()) for watcher in cut]

    def replay(self, after: int) -> list[LiveFrame]:
        """What is kept past `after`."""
        return [frame for frame in self._buffer if frame.offset > after]

    def attach(self, watcher: MemoryObjectSendStream[LiveFrame]) -> None:
        """A watcher served every frame kept from now on."""
        self._watchers.add(watcher)

    def detach(self, watcher: MemoryObjectSendStream[LiveFrame]) -> None:
        """A watcher served no more, and closed."""
        self._watchers.discard(watcher)
        watcher.close()

    def close(self) -> None:
        """Every watcher closed."""
        _ = [watcher.close() for watcher in self._watchers]

    def summary(self, name: str) -> LiveSummary | None:
        """The thread as a picker lists it, or none while nothing was written."""
        return (
            None
            if self._last is None
            else LiveSummary(thread=name, offset=self._offset, runs=tuple(self._runs), last=self._last)
        )
