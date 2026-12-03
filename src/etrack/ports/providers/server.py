"""ports/providers/server: an ASGI app served from the host's process — opened, answering at `url`, closed with the host."""

from typing import Protocol, runtime_checkable

from etrack.ports.providers.base import ProviderPort


@runtime_checkable
class ServerPort(ProviderPort, Protocol):
    """An app served while the provider is open; `url` is where it answers."""

    @property
    def url(self) -> str: ...
