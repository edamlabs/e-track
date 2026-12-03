"""providers/adapters/bus/anyio/models: one sink of the bus — its policy and the bounded stream to its worker."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream

    from etrack.models.providers.bus import Select
    from etrack.models.shared.event import Redact, RunEvent
    from etrack.ports.providers.sink import SinkPort


@dataclass(slots=True)
class Subscription:
    """One sink, its policy, and the bounded stream between the bus and its worker."""

    name: str
    sink: SinkPort
    select: Select | None
    redact: Redact | None
    send: MemoryObjectSendStream[RunEvent]
    receive: MemoryObjectReceiveStream[RunEvent]
