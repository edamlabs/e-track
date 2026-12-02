"""logic/viewer/viewer: Viewer — the live canvas of a system: its declared graph, laid out once, and every thread it keeps.

Hand it the sink that keeps the frames (`LiveAdapter`, or any `WatchPort`) and the graph a topology adapter read; it
places the graph and builds the app. `labels` names nodes for people — by node id, over any label the graph declared —
for graphs whose nodes you did not declare yourself (a library's middleware, a mounted subgraph); `kinds` gives their
nature the same way, so the canvas colours them by family. The host chooses where it lives: mounted in its own ASGI app (`viewer.app` under
any prefix) or served on a port of its own, in the same process (`GranianAdapter(viewer.app)`)."""

from types import MappingProxyType
from typing import TYPE_CHECKING

from etrack.api.viewer import ViewerApi
from etrack.processors.layout.processor import LayoutProcessor

if TYPE_CHECKING:
    from collections.abc import Mapping

    from etrack.models.providers.server import Asgi
    from etrack.models.providers.topology import Topology
    from etrack.models.shared.event import EventKind
    from etrack.ports.providers.sink import WatchPort


class Viewer:
    """One system's canvas: the topology placed on its grid, the threads read from the watched sink."""

    __slots__ = ("_api", "_topology")

    def __init__(
        self,
        watch: WatchPort,
        topology: Topology,
        labels: Mapping[str, str] = MappingProxyType({}),
        kinds: Mapping[str, EventKind] = MappingProxyType({}),
    ) -> None:
        self._topology = LayoutProcessor().place(topology.named(labels, kinds))
        self._api = ViewerApi(self._topology, watch)

    ############################################################

    ##### PUBLIC #####

    @property
    def topology(self) -> Topology:
        """The declared graph as the canvas draws it: ranks, lanes and loops set."""
        return self._topology

    @property
    def app(self) -> Asgi:
        """The ASGI app: `/api/topology`, `/api/threads`, `/api/threads/{thread}/events` (SSE), the canvas at `/`."""
        return self._api.asgi
