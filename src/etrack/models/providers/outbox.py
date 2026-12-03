"""models/providers/outbox: what the outbox stores — an item, where it stands, how often it was tried."""

from datetime import datetime
from enum import StrEnum, auto

import msgspec


class EntryState(StrEnum):
    """Where an item stands: waiting to be delivered (due or leased), or given up."""

    PENDING = auto()
    DEAD = auto()


class Entry(msgspec.Struct, frozen=True, kw_only=True):
    """An item in the outbox: its key, its encoded body, where it stands, how often it was tried, when it was appended,
    when it is next due, and why it last failed."""

    key: str
    item: bytes
    state: EntryState
    attempts: int
    created: datetime
    due: datetime
    reason: str | None = None
