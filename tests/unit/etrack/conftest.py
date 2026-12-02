"""tests/unit/etrack: the doubles every layer's tests share — a bus that keeps what it is handed, sinks that record.

`Collector` is a `BusPort` that keeps every published event in order; `RecordingSink` a `SinkPort` that keeps every
view it is sent (whole record, every phase), `SlowSink` one that takes its time and `BrokenSink` one that always
raises. `frame` builds a valid `RunEvent` with only the fields a test cares about."""

from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Self, Unpack

import anyio
import msgspec
import pytest

from etrack.models.providers.base import Isolation, Locality, ProviderSpec, Workload
from etrack.models.providers.bus import Delivery
from etrack.models.shared.event import EventKind, EventPhase, EventView, RunEvent

if TYPE_CHECKING:
    from collections.abc import Mapping

    from etrack.models.providers.bus import Select
    from etrack.models.shared.event import Redact
    from etrack.ports.providers.sink import SinkPort
    from support.events import FrameFields

RUN = "0" * 31 + "1"


class Collector:
    """A bus that delivers nothing: it keeps every published event, in order."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("collector", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)

    def __init__(self) -> None:
        self.events: list[RunEvent] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def health(self) -> bool:
        return True

    def publish(self, event: RunEvent) -> None:
        self.events.append(event)

    def subscribe(
        self,
        sink: SinkPort,
        select: Select | None = None,
        *,
        redact: Redact | None = None,
        delivery: Delivery = Delivery.BEST_EFFORT,
    ) -> None:
        return None

    @property
    def dropped(self) -> Mapping[str, int]:
        return MappingProxyType({})


class RecordingSink:
    """A sink that keeps every view it is sent."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("recording", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)
    view: ClassVar[type[EventView]] = RunEvent
    phases: ClassVar[frozenset[EventPhase]] = frozenset(EventPhase)

    def __init__(self) -> None:
        self.views: list[EventView] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def health(self) -> bool:
        return True

    @property
    def events(self) -> list[RunEvent]:
        """The views kept, each read as the frame it narrows."""
        return [RunEvent.project(view) for view in self.views]

    async def send(self, view: EventView) -> None:
        self.views.append(view)


class SlowSink(RecordingSink):
    """A sink that takes a while per view."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("slow", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)

    async def send(self, view: EventView) -> None:
        await anyio.sleep(0.01)
        await super().send(view)


class BrokenSink(RecordingSink):
    """A sink that refuses every view."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("broken", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)

    async def send(self, view: EventView) -> None:
        msg = "refused"
        raise RuntimeError(msg)


def frame(seq: int = 0, phase: EventPhase = EventPhase.START, **fields: Unpack[FrameFields]) -> RunEvent:
    """A valid frame of run RUN: span `s{seq}` unless named, a NODE unless told otherwise."""
    base: dict[str, Any] = {"run_id": RUN, "thread_id": "t1", "seq": seq, "id": f"s{seq}", "kind": EventKind.NODE}
    return msgspec.convert({**base, "phase": phase, **fields}, RunEvent)


@pytest.fixture
def collector() -> Collector:
    return Collector()


@pytest.fixture
def recording() -> RecordingSink:
    return RecordingSink()
