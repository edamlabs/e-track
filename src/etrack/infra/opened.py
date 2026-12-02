"""infra/opened: Opened — the one shape of a resource a provider holds only while open."""

from typing import TYPE_CHECKING, Protocol, Self, overload, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable


@runtime_checkable
class Named(Protocol):
    """What `Opened` reads of a spec: its name (a `ProviderSpec` meets it by shape, so `infra` imports no port)."""

    @property
    def name(self) -> str:
        """The spec's name, what `Opened` reads of it."""


@runtime_checkable
class Holder(Protocol):
    """What holds an `Opened`: anything that declares a spec, every provider."""

    @property
    def spec(self) -> Named:
        """The spec the holder declares."""


class Opened[T]:
    """A resource a provider holds only between enter and exit (a pool, a client, a loop).

    Declared on the class (`client = Opened[httpx.AsyncClient](SinkError)`), stored in the private slot of its name
    (`_client`): set on enter, deleted on exit — deleting twice is quiet —, and read before open, or after close, it
    raises the provider's own error, built by `refuse`. Never `None` in between: the type is `T`."""

    __slots__ = ("_refuse", "_slot")

    def __init__(self, refuse: Callable[[str], Exception]) -> None:
        self._refuse = refuse
        self._slot = ""

    ##### PUBLIC #####

    def __set_name__(self, owner: type, name: str) -> None:
        self._slot = f"_{name}"

    @overload
    def __get__(self, instance: None, owner: type) -> Self: ...

    @overload
    def __get__(self, instance: Holder, owner: type) -> T: ...

    def __get__(self, instance: Holder | None, owner: type) -> Self | T:
        match instance:
            case None:
                return self
            case provider:
                try:
                    return getattr(provider, self._slot)
                except AttributeError:
                    msg = f"{provider.spec.name}: not open, the lifespan opens it"
                    raise self._refuse(msg) from None

    def __set__(self, instance: Holder, value: T) -> None:
        setattr(instance, self._slot, value)

    def __delete__(self, instance: Holder) -> None:
        try:
            delattr(instance, self._slot)
        except AttributeError:
            return
