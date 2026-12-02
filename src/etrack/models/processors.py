"""models/processors: what the processors' own signatures carry."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from etrack.models.event import Failure, Outcome, Part, Usage
    from etrack.models.shared.payload import Payload


class FoldFrame(TypedDict, total=False):
    """What a fold stamps on a frame beyond its span: a delta's part and call, a close's measures, the root's words."""

    part: Part
    call_id: str
    latency_ms: float
    usage: Usage | None
    error: Failure | None
    input: str | None
    output: str | None
    outcome: Outcome
    attributes: Payload
