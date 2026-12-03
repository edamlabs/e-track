"""processors/fold/models: what a fold keeps of a span still running, and what it stamps on a frame beyond its span."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from etrack.models.providers.source import Edge
    from etrack.models.shared.event import Failure, Outcome, Part, Usage
    from etrack.models.shared.payload import Payload


@dataclass(frozen=True, slots=True)
class OpenSpan:
    """A kept span still running: the edge it opened with, its visible parent, its visit and when it began."""

    edge: Edge
    parent: str | None
    visit: int | None
    began: float


class FoldFrame(TypedDict, total=False):
    """What a fold stamps on a frame beyond its span: a delta's part and call, a close's measures, the root's words."""

    part: Part
    call_id: str | None
    latency_ms: float
    usage: Usage | None
    error: Failure | None
    input: str | None
    output: str | None
    outcome: Outcome
    attributes: Payload
