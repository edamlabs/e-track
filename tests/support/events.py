"""tests/support/events: a run's emitted frames read back — by kind and phase, by name, by lineage."""

from typing import TYPE_CHECKING, TypedDict

from etrack.models.shared.event import EventKind, EventPhase, Failure, ModelRef, Outcome, Part, RunEvent, Usage

if TYPE_CHECKING:
    from datetime import datetime

    from etrack.models.shared.payload import Payload


class FrameFields(TypedDict, total=False):
    """Every field of a frame a test may set; the sequence and the phase are the builder's own parameters."""

    run_id: str
    thread_id: str
    id: str
    parent: str
    kind: EventKind
    name: str
    node: str
    ns: str
    step: int | None
    visit: int | None
    part: Part | None
    message_id: str
    call_id: str
    at: datetime
    latency_ms: float | None
    model: ModelRef | None
    usage: Usage | None
    error: Failure | None
    input: str | None
    output: str | None
    outcome: Outcome | None
    payload: Payload
    attributes: Payload


def lineage(spans: dict[str, RunEvent], span: str | None) -> list[EventKind]:
    """The kinds from a span up to the root."""
    return [spans[span].kind, *lineage(spans, spans[span].parent)] if span else []


def kinds(emitted: list[RunEvent], phase: EventPhase = EventPhase.START) -> list[tuple[EventKind, str | None]]:
    """The kind and name of every frame of a phase, in order."""
    return [(event.kind, event.name) for event in emitted if event.phase is phase]


def by(emitted: list[RunEvent], kind: EventKind, phase: EventPhase) -> list[RunEvent]:
    """The frames of one kind in one phase, in order."""
    return [event for event in emitted if event.kind is kind and event.phase is phase]
