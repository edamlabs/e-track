"""models/providers/source: what a source reports — a span as it first sees it."""

import msgspec

from etrack.models.shared.event import EventKind, ModelRef
from etrack.models.shared.payload import Payload


class Edge(msgspec.Struct, frozen=True, kw_only=True):
    """A span as a source first sees it: its id, its raw parent, what it is — `None` when it is plumbing — and where."""

    id: str
    parent: str | None = None
    kind: EventKind | None
    name: str | None = None
    node: str | None = None
    ns: str | None = None
    step: int | None = None
    message_id: str | None = None
    call_id: str | None = None
    model: ModelRef | None = None
    payload: Payload = msgspec.field(default_factory=dict)
    attributes: Payload = msgspec.field(default_factory=dict)
