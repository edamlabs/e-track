"""ports/providers/topology: the graph a system declares, read from a framework — before it runs.

A topology adapter reads a framework's compiled graph into `Topology` values; the layout processor places them."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from etrack.ports.providers.base import ProviderPort

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from etrack.models.providers.topology import Topology
    from etrack.models.shared.payload import Payload


@runtime_checkable
class TopologyPort(ProviderPort, Protocol):
    """A framework's compiled graph read as a topology, unplaced."""

    def read(self, graph: object) -> Topology: ...


class StringifiablePort(Protocol):
    """Whatever renders as text: an arc's data is a branch name, a count, or nothing to say."""

    def __str__(self) -> str: ...


@runtime_checkable
class ArcViewPort(Protocol):
    """What a topology adapter reads of an arc, whichever reading it comes from: its ends, its branch, its kind."""

    ##### PUBLIC #####

    @property
    def source(self) -> str: ...

    @property
    def target(self) -> str: ...

    @property
    def data(self) -> StringifiablePort | None: ...

    @property
    def conditional(self) -> bool: ...


@runtime_checkable
class DrawnNodePort(Protocol):
    """What a topology adapter reads of a node of a compiled graph: its name and the metadata it was declared with."""

    ##### PUBLIC #####

    @property
    def name(self) -> str: ...

    @property
    def metadata(self) -> Payload | None: ...


@runtime_checkable
class DrawnPort(Protocol):
    """What a topology adapter reads of a compiled graph's drawing: its nodes by id, its arcs."""

    ##### PUBLIC #####

    @property
    def nodes(self) -> Mapping[str, DrawnNodePort]: ...

    @property
    def edges(self) -> Sequence[ArcViewPort]: ...
