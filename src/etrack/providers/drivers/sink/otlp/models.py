"""providers/drivers/sink/otlp/models: what a span needs of a frame."""

from datetime import datetime

import msgspec

from etrack.models.shared.event import EventKind, EventPhase, EventView, Failure, ModelRef, Outcome, Part, Usage
from etrack.models.shared.payload import Payload


class OtlpView(EventView, frozen=True, kw_only=True):
    """What a span needs of a frame: its place in the tree, its time, what it carried and what it cost."""

    run_id: str
    thread_id: str | None = None
    id: str
    parent: str | None = None
    kind: EventKind
    phase: EventPhase
    name: str | None = None
    node: str | None = None
    step: int | None = None
    visit: int | None = None
    part: Part | None = None
    call_id: str | None = None
    at: datetime
    model: ModelRef | None = None
    usage: Usage | None = None
    error: Failure | None = None
    input: str | None = None
    output: str | None = None
    outcome: Outcome | None = None
    payload: Payload = msgspec.field(default_factory=dict)
    attributes: Payload = msgspec.field(default_factory=dict)
