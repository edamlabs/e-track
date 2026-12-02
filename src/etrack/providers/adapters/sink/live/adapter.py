"""providers/adapters/sink/live/adapter: LiveAdapter — every frame kept per thread for replay, and pushed to who watches.

A thread is a conversation: its frames, across runs, get a thread-wide `offset` (contiguous, from 0) and the last
`buffer` of them are kept. `watch(thread, after)` replays what is kept past the cursor, then follows live — a client
that reconnects with the last offset it saw misses nothing still buffered. A watcher that lags more than `backlog`
frames is cut off rather than slowing the bus; threads beyond `threads` are evicted, least recently written first.
`threads()` lists what is kept, the most recently written first: each thread's next offset, its runs and when it last
wrote — what a viewer offers to pick from."""

from collections import OrderedDict
from typing import TYPE_CHECKING, ClassVar, Final, Self, Unpack

import anyio

from etrack.infra.defaults import defaults
from etrack.infra.logger import logger
from etrack.models.providers.base import Isolation, Locality, ProviderSpec, Workload
from etrack.models.providers.sink import LiveFrame, LiveSummary
from etrack.models.shared.event import EventPhase, RunEvent
from etrack.ports.providers.sink import SinkPort, WatchPort
from etrack.providers.adapters.sink.live.handle import LiveThread

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from etrack.infra.config.providers import LiveConfig
    from etrack.models.shared.event import EventView

PHASES: Final[frozenset[EventPhase]] = frozenset(EventPhase)


class LiveAdapter(SinkPort, WatchPort):
    """The live sink: the whole record, every phase, kept and pushed in memory."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("live", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)
    view: ClassVar[type[EventView]] = RunEvent
    phases: ClassVar[frozenset[EventPhase]] = PHASES

    __slots__ = ("_conf", "_threads")

    def __init__(self, **given: Unpack[LiveConfig]) -> None:
        """Keyword arguments as `LiveConfig` names them; what is not given, ETRACK_LIVE_* fills (`infra/defaults`)."""
        self._conf = defaults.live(**given)
        self._threads: OrderedDict[str, LiveThread] = OrderedDict()

    ##### PRIVATE #####

    def _common_thread(self, thread: str) -> LiveThread:
        match self._threads.get(thread):
            case LiveThread() as known:
                self._threads.move_to_end(thread)
                return known
            case _:
                created = LiveThread(self._conf["buffer"])
                self._threads[thread] = created
                _ = len(self._threads) > self._conf["threads"] and self._send_evict()
                return created

    def _send_evict(self) -> None:
        thread, evicted = self._threads.popitem(last=False)
        evicted.close()
        logger.debug("live thread evicted", thread=thread)

    ############################################################

    ##### PUBLIC #####

    async def __aenter__(self) -> Self:
        logger.info("live opened", buffer=self._conf["buffer"], threads=self._conf["threads"])
        return self

    async def __aexit__(self, *exc: object) -> None:
        _ = [watched.close() for watched in self._threads.values()]
        self._threads.clear()
        logger.info("live closed")

    async def health(self) -> bool:
        """Always ready: the buffer lives in this process."""
        return True

    async def send(self, view: EventView) -> None:
        """Keep the frame under its thread's next offset and push it to every watcher."""
        event = RunEvent.project(view)
        self._common_thread(event.thread_id or "").keep(event)

    async def watch(self, thread: str, after: int = -1) -> AsyncIterator[LiveFrame]:
        """The thread's kept frames past `after`, then every new one, until the watcher lags, is evicted or leaves."""
        watched = self._common_thread(thread)
        send, receive = anyio.create_memory_object_stream[LiveFrame](self._conf["backlog"])
        ### replay and registration happen with no await between them: no frame falls in the gap.
        replay = watched.replay(after)
        watched.attach(send)
        ### a watch is a loop by nature, alive as long as the client: a comprehension cannot yield across awaits.
        try:
            async with receive:
                for frame in replay:
                    yield frame
                async for frame in receive:
                    yield frame
        finally:
            watched.detach(send)

    def threads(self) -> tuple[LiveSummary, ...]:
        """Every kept thread that has written, the most recently written first."""
        summaries = (kept.summary(name) for name, kept in self._threads.items())
        return tuple(
            sorted((summary for summary in summaries if summary), key=lambda summary: summary.last, reverse=True)
        )

    def offset(self, thread: str) -> int:
        """The offset the thread's next frame will take: how many frames it has had."""
        return self._threads[thread].offset if thread in self._threads else 0
