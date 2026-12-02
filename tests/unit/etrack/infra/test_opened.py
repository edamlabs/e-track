"""tests/unit/etrack/infra/opened: a resource a provider holds only while open — its own error before and after."""

from typing import ClassVar

import pytest

from etrack.infra.errors import SinkError
from etrack.infra.opened import Opened
from etrack.models.providers.base import Isolation, Locality, ProviderSpec, Workload


class Holding:
    """A provider with one resource held between enter and exit."""

    spec: ClassVar[ProviderSpec] = ProviderSpec("holding", Locality.EMBEDDED, Workload.IO_BOUND, Isolation.LOOP)
    pool = Opened[int](SinkError)

    __slots__ = ("_pool",)


async def test_opened_read_before_open_refused() -> None:
    with pytest.raises(SinkError, match="holding: not open"):
        _ = Holding().pool


async def test_opened_held_between_set_and_delete() -> None:
    holder = Holding()
    holder.pool = 7
    assert holder.pool == 7
    del holder.pool
    with pytest.raises(SinkError):
        _ = holder.pool


async def test_opened_delete_twice_quiet() -> None:
    holder = Holding()
    del holder.pool
    del holder.pool


async def test_opened_on_the_class_is_the_descriptor() -> None:
    assert isinstance(Holding.pool, Opened)
