"""models/providers/server: what a server serves — an ASGI app."""

from collections.abc import Awaitable, Callable

### ASGI 3: an app is a coroutine of (scope, receive, send). Frameworks type the three their own way (Litestar's scopes
### are TypedDicts, a parameter contravariant), so the contract is the gradual signature every app and server meet.
type Asgi = Callable[..., Awaitable[None]]
