"""models/providers/topology: the graph a system declares, before it runs — nodes, arcs, and where each sits on a grid.

`rank` is the step from the entry, `lane` the slot within it; `loop` marks the arc that closes a cycle against the flow."""

from typing import TYPE_CHECKING, Self

import msgspec

from etrack.models.shared.event import EventKind

if TYPE_CHECKING:
    from collections.abc import Mapping


class TopologyNode(msgspec.Struct, frozen=True, kw_only=True):
    """One declared node: its id, the name a span carries when it runs, the label a person reads, what it is, its place
    once laid out. `name` ties the node to its spans and never changes; `label` is display only — none, the name is
    shown; `kind` is its nature in the spans' vocabulary (an agent, a tool, a model call…) — a plain step is a `NODE`."""

    id: str
    name: str
    label: str | None = None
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
    label: str | None = None
    loop: bool = False


class Topology(msgspec.Struct, frozen=True, kw_only=True):
    """The declared graph: its nodes, its arcs, and the grid's extent once placed."""

    nodes: tuple[TopologyNode, ...]
    edges: tuple[TopologyEdge, ...]
    ranks: int = 0
    lanes: int = 0

    ##### PUBLIC #####

    def named(self, labels: Mapping[str, str], kinds: Mapping[str, EventKind]) -> Self:
        """The topology with the host's labels and kinds over the declared ones, matched by node id."""
        nodes = tuple(
            msgspec.structs.replace(node, label=labels.get(node.id, node.label), kind=kinds.get(node.id, node.kind))
            for node in self.nodes
        )
        return msgspec.structs.replace(self, nodes=nodes)
