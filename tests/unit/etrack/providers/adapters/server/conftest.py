"""tests/unit/etrack/providers/adapters/server: the smallest ASGI app a server can be handed."""

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from etrack.models.providers.server import Asgi

type Message = Mapping[str, object]


@pytest.fixture
def hello() -> Asgi:
    """200 and a word for every request, lifespan accepted."""

    async def app(
        scope: Message, receive: Callable[[], Awaitable[Message]], send: Callable[[Message], Awaitable[None]]
    ) -> None:
        match scope["type"]:
            case "lifespan":
                ### a lifespan loop answers every message until shutdown.
                while (message := await receive())["type"] != "lifespan.shutdown":
                    await send({"type": f"{message['type']}.complete"})
                await send({"type": "lifespan.shutdown.complete"})
            case _:
                await send(
                    {"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/plain")]}
                )
                await send({"type": "http.response.body", "body": b"hello"})

    return app
