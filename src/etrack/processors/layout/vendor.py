"""processors/layout/vendor: the visitor the layout corrects — a depth-first walk keeping the arcs that close a cycle."""

from typing import override

import rustworkx as rx


class BackEdges(rx.visit.DFSVisitor):
    """Collects the arcs a depth-first walk meets pointing back at a node still open: the cycles' closing arcs."""

    def __init__(self) -> None:
        self.found: set[tuple[int, int]] = set()

    @override
    def back_edge(self, e: tuple[int, int, object]) -> None:
        self.found.add((e[0], e[1]))
