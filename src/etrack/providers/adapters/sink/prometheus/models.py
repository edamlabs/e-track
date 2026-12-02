"""providers/adapters/sink/prometheus/models: what a metric needs of a frame."""

import msgspec

from etrack.models.shared.event import EventKind, EventPhase, EventView, Failure, ModelRef, Usage
from etrack.models.shared.payload import Payload


class PrometheusView(EventView, frozen=True, kw_only=True):
    """What a metric needs of a frame: what it is, how it ended, how long it took, what it spent."""

    kind: EventKind
    phase: EventPhase
    name: str | None = None
    node: str | None = None
    latency_ms: float | None = None
    model: ModelRef | None = None
    usage: Usage | None = None
    error: Failure | None = None
    payload: Payload = msgspec.field(default_factory=dict)
    attributes: Payload = msgspec.field(default_factory=dict)
