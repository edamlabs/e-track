"""providers/drivers/sink/http/models: where a driver's items stand."""

import msgspec


class DeliveryReport(msgspec.Struct, frozen=True, kw_only=True):
    """Where a driver's items stand: delivered, refused in the end, refused by the gate for a missing key, and — with an
    outbox — still pending and dead."""

    sent: int
    failed: int
    missing: int
    pending: int = 0
    dead: int = 0
