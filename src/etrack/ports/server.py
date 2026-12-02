"""ports/server: serving an ASGI app from the host's own process — opened, answering at `url`, closed with the host."""

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

from etrack.ports.provider import ProviderPort

### ASGI 3: an app is a coroutine of (scope, receive, send). Frameworks type the three their own way (Litestar's scopes
### are TypedDicts, a parameter contravariant), so the contract is the gradual signature every app and server meet.
type Asgi = Callable[..., Awaitable[None]]


@runtime_checkable
class ServerPort(ProviderPort, Protocol):
    """An app served while the provider is open; `url` is where it answers."""

    @property
    def url(self) -> str: ...
