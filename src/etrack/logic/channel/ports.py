"""logic/channel/ports: what a consumer of the channel asks of it — a logger that validates, and a record already built."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from structlog.typing import FilteringBoundLogger

    from etrack.models.shared.event import RunEvent


@runtime_checkable
class ChannelPort(Protocol):
    """The emission point of one process: a logger of its own, the record it validates into, and `emit`."""

    ##### PUBLIC #####

    @property
    def log(self) -> FilteringBoundLogger: ...

    @property
    def model(self) -> type[RunEvent]: ...

    def emit(self, event: RunEvent) -> None: ...
