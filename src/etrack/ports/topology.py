"""ports/topology: the graph a system declares, before it runs — nodes, arcs, and where each sits on a grid.

A topology adapter reads a framework's compiled graph into these values; the layout processor places them. `rank` is
the step from the entry, `lane` the slot within it; `loop` marks the arc that closes a cycle against the flow."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

import msgspec

from etrack.models.event import EventKind
from etrack.ports.provider import ProviderPort

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from etrack.models.shared.payload import Payload


##### VALUES #####
class TopologyNode(msgspec.Struct, frozen=True, kw_only=True):
    """One declared node: its id, the name a span carries when it runs, the label a person reads, what it is, its place
    once laid out. `name` ties the node to its spans and never changes; `label` is display only — empty, the name is
    shown; `kind` is its nature in the spans' vocabulary (an agent, a tool, a model call…) — a plain step is a `NODE`."""

    id: str
    name: str
    label: str = ""
    kind: EventKind = EventKind.NODE
    entry: bool = False
    exit: bool = False
    rank: int = 0
    lane: int = 0


class TopologyEdge(msgspec.Struct, frozen=True, kw_only=True):
    """One declared arc: conditional when a router chooses it, `loop` when it closes a cycle."""

    id: str
    source: str
    target: str
    conditional: bool = False
    label: str = ""
    loop: bool = False


class Topology(msgspec.Struct, frozen=True, kw_only=True):
    """The declared graph: its nodes, its arcs, and the grid's extent once placed."""

    nodes: tuple[TopologyNode, ...]
    edges: tuple[TopologyEdge, ...]
    ranks: int = 0
    lanes: int = 0


##### PORT #####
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
