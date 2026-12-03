"""tests/unit/etrack/processors: the fold on a fixed run scope with the frames it emits, edges to feed it, graphs to lay out."""

from typing import TYPE_CHECKING, Unpack

import pytest

from etrack.models.providers.source import Edge
from etrack.models.providers.topology import Topology, TopologyEdge, TopologyNode
from etrack.models.shared.event import EventKind, RunEvent, RunScope
from etrack.processors.fold.processor import FoldProcessor
from unit.etrack.conftest import RUN

if TYPE_CHECKING:
    from collections.abc import Callable

    from etrack.providers.adapters.source.langgraph.models import EdgeFields


@pytest.fixture
def scope() -> RunScope:
    return RunScope(run_id=RUN, thread_id="t1")


@pytest.fixture
def emitted() -> list[RunEvent]:
    return []


@pytest.fixture
def fold(scope: RunScope, emitted: list[RunEvent]) -> FoldProcessor:
    return FoldProcessor(scope, emitted.append)


@pytest.fixture
def edge() -> Callable[..., Edge]:
    """An edge of span `span`: a NODE under `parent` unless told otherwise, named after the span."""

    def build(
        span: str,
        parent: str = "",
        kind: EventKind | None = EventKind.NODE,
        name: str | None = None,
        **fields: Unpack[EdgeFields],
    ) -> Edge:
        return Edge(id=span, parent=parent, kind=kind, name=name or span, **fields)

    return build


@pytest.fixture
def topology() -> Callable[..., Topology]:
    """A topology from `(source, target)` arcs; nodes are the arcs' ends unless `names` lists them."""

    def build(arcs: list[tuple[str, str]], names: list[str] | None = None) -> Topology:
        ids = names or sorted({end for arc in arcs for end in arc})
        nodes = tuple(TopologyNode(id=name, name=name, entry=name == "start") for name in ids)
        edges = tuple(TopologyEdge(id=f"{a}>{b}", source=a, target=b) for a, b in arcs)
        return Topology(nodes=nodes, edges=edges)

    return build
