"""tests/unit/etrack/processors/layout/processor: ranks by flow, lanes by barycenter, loops marked, unknown arcs refused."""

from typing import TYPE_CHECKING

import pytest

from etrack.infra.errors import LayoutError
from etrack.models.providers.topology import Topology, TopologyEdge, TopologyNode
from etrack.processors.layout.processor import LayoutProcessor

if TYPE_CHECKING:
    from collections.abc import Callable


async def test_layout_ranks_chain(topology: Callable[..., Topology]) -> None:
    placed = LayoutProcessor().place(topology([("start", "a"), ("a", "b"), ("b", "end")]))
    assert {node.id: node.rank for node in placed.nodes} == {"start": 0, "a": 1, "b": 2, "end": 3}
    assert (placed.ranks, placed.lanes) == (4, 1)


async def test_layout_loop_marked(topology: Callable[..., Topology]) -> None:
    placed = LayoutProcessor().place(
        topology([("start", "agent"), ("agent", "gate"), ("gate", "agent"), ("gate", "end")])
    )
    loops = [(edge.source, edge.target) for edge in placed.edges if edge.loop]
    assert loops == [("gate", "agent")]
    assert {node.id: node.rank for node in placed.nodes}["gate"] == 2


async def test_layout_lanes_fan_out(topology: Callable[..., Topology]) -> None:
    placed = LayoutProcessor().place(topology([("start", "x"), ("start", "y"), ("x", "end"), ("y", "end")]))
    lanes = {node.id: (node.rank, node.lane) for node in placed.nodes}
    assert lanes["x"] == (1, 0)
    assert lanes["y"] == (1, 1)
    assert placed.lanes == 2


async def test_layout_empty() -> None:
    placed = LayoutProcessor().place(Topology(nodes=(), edges=()))
    assert (placed.ranks, placed.lanes) == (0, 0)


async def test_layout_refuses_unknown_arc(topology: Callable[..., Topology]) -> None:
    with pytest.raises(LayoutError, match="ghost"):
        LayoutProcessor().place(topology([("start", "ghost")], names=["start"]))


async def test_layout_keeps_what_nodes_carry() -> None:
    labelled = Topology(
        nodes=(TopologyNode(id="a", name="a", label="Start here", entry=True), TopologyNode(id="b", name="b")),
        edges=(TopologyEdge(id="a>b", source="a", target="b", label="go"),),
    )
    placed = LayoutProcessor().place(labelled)
    assert (placed.nodes[0].label, placed.nodes[1].rank, placed.edges[0].label) == ("Start here", 1, "go")
