"""ports/providers/source: where a framework's run enters — a source turns its hooks into edges of a span tree.

A source knows its framework and nothing of what follows: it reports each span it sees as an `Edge` (its `kind`, or
`None` for plumbing the tree folds away), each streamed piece as a delta, each close with what it left. The
`FoldPort` behind it orders, parents and stamps them. `bind` takes the host's own run configuration and hands it back
with the source's hook attached and the run's id pinned, so the framework names the run as the tree does."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from etrack.ports.providers.base import ProviderPort

if TYPE_CHECKING:
    from etrack.models.providers.source import Edge
    from etrack.models.shared.event import Failure, Part, RunScope, Usage
    from etrack.models.shared.payload import Payload


@runtime_checkable
class FoldPort(Protocol):
    """What a source reports to: spans opened, pieces streamed, spans closed, and frames that open and close at once."""

    ##### PUBLIC #####

    def open(self, edge: Edge) -> None: ...

    def delta(self, span: str, part: Part, payload: Payload, call_id: str | None = None) -> None: ...

    def close(self, span: str, payload: Payload, usage: Usage | None = None, error: Failure | None = None) -> None: ...

    def instant(self, edge: Edge) -> None: ...


@runtime_checkable
class LocatePort(Protocol):
    """A source that can tell which of its spans is running where the caller stands: its raw id, none when none."""

    def locate(self) -> str | None: ...


@runtime_checkable
class SourcePort[C](ProviderPort, Protocol):
    """A framework's run hooked to a fold: the host's config in, the same config with the hook and the run id out."""

    def bind(self, fold: FoldPort, scope: RunScope, config: C) -> C: ...
