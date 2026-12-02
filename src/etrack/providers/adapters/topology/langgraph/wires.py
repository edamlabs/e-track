"""providers/adapters/topology/langgraph/wires: `Graph.to_json()` as LangChain exports it."""

import msgspec

from etrack.models.shared.payload import Payload


class GraphNode(msgspec.Struct, frozen=True, kw_only=True):
    """A node of `Graph.to_json()`: its id, its data — the runnable's description, a name, or nothing — and metadata."""

    id: str
    data: Payload | str | None = None
    metadata: Payload | None = None


class GraphEdge(msgspec.Struct, frozen=True, kw_only=True):
    """An arc of `Graph.to_json()`: its ends, the branch name a router gave it, and whether a router chooses it."""

    source: str
    target: str
    data: Payload | str | None = None
    conditional: bool = False


class GraphJson(msgspec.Struct, frozen=True, kw_only=True):
    """`Graph.to_json()` as it is exported: nodes and edges."""

    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
