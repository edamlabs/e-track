"""ports/providers/sink: a client of the event stream — it declares the view it reads and the phases it wants.

A sink never sees the whole record: the bus narrows each event onto the sink's `view` before handing it over, and
skips the phases the sink did not ask for before queueing — a sink that ignores token deltas never pays for them.

A remote sink signs its requests through a `SignerPort` and tells its refusals apart (`Refusal`): worth another attempt,
or final. A sink that keeps what it took may also be watched: `WatchPort` replays a thread's frames past a cursor, then follows
them live, and lists the threads it keeps — what a viewer reads, whatever sink keeps the frames."""

from typing import TYPE_CHECKING, ClassVar, Protocol, runtime_checkable

from etrack.ports.providers.base import ProviderPort

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping

    from etrack.models.providers.sink import LiveFrame, LiveSummary
    from etrack.models.shared.event import EventKind, EventPhase, EventView


@runtime_checkable
class SinkPort(ProviderPort, Protocol):
    """A consumer of views: what it reads, which phases reach it, and the one call that delivers."""

    view: ClassVar[type[EventView]]
    phases: ClassVar[frozenset[EventPhase]]

    async def send(self, view: EventView) -> None: ...


@runtime_checkable
class SignerPort(Protocol):
    """What signs a request to a remote sink: the headers for the next one — a token refreshed when due, an identity of
    the host's own. The configured `Auth` meets it; a host hands its own to a driver."""

    async def headers(self) -> Mapping[str, str]: ...


@runtime_checkable
class WatchPort(Protocol):
    """A thread followed live: its frames past `after`, then every new one; and the threads there are to follow."""

    def watch(self, thread: str, after: int = -1) -> AsyncIterator[LiveFrame]: ...

    def threads(self) -> tuple[LiveSummary, ...]: ...


@runtime_checkable
class KindViewPort(Protocol):
    """A view that says what each frame is: a sink may keep only some kinds."""

    @property
    def kind(self) -> EventKind: ...
