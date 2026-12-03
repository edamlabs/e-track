"""ports/providers/bus: the fan-out between channel and sinks — publish never waits, each sink has its own worker.

`publish` returns at once from any thread: a full sink drops the event and counts it, it never slows the producer. A
subscription may carry a `Select`, the project's policy for that sink: the event as is, transformed, or `None` to
leave it out — and a `Redact`, that sink's own mask over what the frame carried (applied before the select). Both run on
the sink's own worker, never on the producer's path. A tracker with no mask of its own and a mask per subscription is
the way one sink receives clear text while the others never do."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from etrack.models.providers.bus import Delivery, Select
from etrack.ports.providers.base import ProviderPort

if TYPE_CHECKING:
    from collections.abc import Mapping

    from etrack.models.shared.event import Redact, RunEvent
    from etrack.ports.providers.sink import SinkPort


@runtime_checkable
class BusPort(ProviderPort, Protocol):
    """Publish without waiting, subscribe a sink with its policy, and count what each sink lost."""

    ##### PUBLIC #####

    def publish(self, event: RunEvent) -> None: ...

    def subscribe(
        self,
        sink: SinkPort,
        select: Select | None = None,
        *,
        redact: Redact | None = None,
        delivery: Delivery = Delivery.BEST_EFFORT,
    ) -> None: ...

    @property
    def dropped(self) -> Mapping[str, int]: ...
