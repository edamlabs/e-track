"""tests/unit/etrack/logic/viewer/viewer: the canvas of a system — its graph placed once, its app answering on the API."""

from litestar.testing import AsyncTestClient

from etrack.logic.viewer.viewer import Viewer
from etrack.models.providers.topology import Topology, TopologyEdge, TopologyNode
from etrack.models.shared.event import EventKind
from etrack.providers.adapters.sink.live.adapter import LiveAdapter


async def test_viewer_places_and_serves() -> None:
    topology = Topology(
        nodes=(TopologyNode(id="a", name="a", entry=True), TopologyNode(id="b", name="b")),
        edges=(TopologyEdge(id="a>b", source="a", target="b"), TopologyEdge(id="b>a", source="b", target="a")),
    )
    viewer = Viewer(watch=LiveAdapter(), topology=topology)
    assert [node.rank for node in viewer.topology.nodes] == [0, 1]
    assert [edge.loop for edge in viewer.topology.edges] == [False, True]
    async with AsyncTestClient(app=viewer.app) as client:
        reply = await client.get("/api/topology")
    assert reply.json()["ranks"] == 2


async def test_viewer_labels_override_by_id() -> None:
    topology = Topology(
        nodes=(
            TopologyNode(id="a", name="a", label="Declared", entry=True),
            TopologyNode(id="b", name="PatchToolCallsMiddleware.before_agent"),
        ),
        edges=(TopologyEdge(id="a>b", source="a", target="b"),),
    )
    viewer = Viewer(watch=LiveAdapter(), topology=topology, labels={"b": "Patch tool calls"})
    assert [(node.name, node.label) for node in viewer.topology.nodes] == [
        ("a", "Declared"),
        ("PatchToolCallsMiddleware.before_agent", "Patch tool calls"),
    ]


async def test_viewer_kinds_override_by_id() -> None:
    topology = Topology(
        nodes=(TopologyNode(id="a", name="a", kind=EventKind.AGENT), TopologyNode(id="b", name="b")),
        edges=(TopologyEdge(id="a>b", source="a", target="b"),),
    )
    viewer = Viewer(watch=LiveAdapter(), topology=topology, kinds={"b": EventKind.TOOL})
    assert [node.kind for node in viewer.topology.nodes] == [EventKind.AGENT, EventKind.TOOL]
