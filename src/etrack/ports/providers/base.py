"""ports/providers/base: the contract of everything the lifespan opens — lifecycle, health and an orienting spec."""

from typing import TYPE_CHECKING, ClassVar, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from etrack.models.providers.base import ProviderSpec


@runtime_checkable
class ProviderPort(Protocol):
    """A singleton the lifespan opens with `async with` and closes in reverse order; `health` never raises."""

    spec: ClassVar[ProviderSpec]

    async def __aenter__(self) -> Self: ...

    async def __aexit__(self, *exc: object) -> None: ...

    async def health(self) -> bool: ...
