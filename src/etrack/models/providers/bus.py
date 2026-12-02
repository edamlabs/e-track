"""models/providers/bus: what the bus takes and promises — the policy of a subscription."""

from collections.abc import Callable
from enum import StrEnum, auto

from etrack.models.shared.event import RunEvent

type Select = Callable[[RunEvent], RunEvent | None]


class Delivery(StrEnum):
    """What a subscription is promised: `BEST_EFFORT` drops what a full queue cannot hold and counts it; `GUARANTEED`
    never drops — its queue grows instead, so subscribe that way only a sink that takes few phases (a run's END) and
    stores what it takes before it sends (an outbox)."""

    BEST_EFFORT = auto()
    GUARANTEED = auto()
